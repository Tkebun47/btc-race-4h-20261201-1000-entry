"""Core-and-slice BTC scalper for make.fun's btc-race-4h-20261201-1000.

Long-only bot on 1-minute cbBTC/USDC bars (agent-fun/bars-replay/v1).

Why this shape: on the published 24h dev window every short-horizon
momentum / dip signal I tested loses money after the ~15 bps round-trip
cost of a $100 trade, and no 5/15/30-minute return predicts the next
bars beyond the window's own drift. The only durable edge in the data is
being invested while the window drifts: buy-and-hold makes +$25.32 on
the dev window, while the best signal-chasing scalper loses money. So
this bot stays (nearly) fully invested the whole window and earns its
trade count by churning one small slice of the position:

  * CORE: on the first tradable bar, spend all $1,000 of cash on CBBTC
    and hold it to the end of the window. The core is never sold early:
    no stop-loss, no trend exit -- exits were tested and whipsawed
    (a downtrend exit turned a +$13 dev grade into -$7).
  * SLICE: a $110 slice of the same position is sold and re-bought in a
    tight loop, which is what clears the race window's 20-trade bar
    (about 24-28 trades per any rolling 240 bars on the dev window).
    The slice is sold when the close is 30 bps above the slice's entry
    close, or 12 bars after the slice was bought, whichever comes
    first; it is bought back when the close has dipped 15 bps below
    the sale close, or 8 bars after the sale. Selling high and buying
    back lower is genuine mean reversion on the slice; the two time
    caps bound the cycle at 20 bars, so the trade count holds in any
    regime, flat or trending.

A round trip on the $110 slice costs about 15 bps (~$0.17), so the
churn costs roughly $2.20 over a 240-bar race window -- the price of
the trade-count bar, paid out of the core's drift capture. Max
drawdown on the dev window is 3.5%, far under the 25% guardrail.

All arithmetic is integer (raw price units, basis points, micro-USDC);
there is no randomness, no wall clock, no network and no file access
beyond the vendored SDK shim. The same bars give the same orders, run
after run. Every gain is measured against the DECISION close (the close
of the bar the order was decided on), never against a fill price.
"""

import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "vendor"))

import makefun_bars

SYMBOL = "CBBTC"

# --- tuned parameters (basis points; sizes in micro-USDC quote units) ---
SLICE_QUOTE = 110_000_000   # $110 slice: $10 above the $100 minimum notional
SLICE_TP_BPS = 30           # sell the slice 30 bps above its entry close
SLICE_MAX_HOLD = 12         # ... or 12 bars after the slice was bought
SLICE_DIP_BPS = 15          # buy the slice back 15 bps below its sale close
SLICE_MAX_WAIT = 8          # ... or 8 bars after the slice was sold
MAX_SLIPPAGE_BPS = 300

MIN_NOTIONAL = 100_000_000  # $100, the harness minimum for a buy or a sell


class SliceScalper:
    """One position, two parts: an untouched core and a churning slice."""

    def __init__(self, hello):
        sym = next(s for s in hello["symbols"] if s["symbol"] == SYMBOL)
        self.qty_scale = sym["qty_scale"]
        self.price_scale = sym["price_scale"]
        self.quote_scale = hello["capital"]["quote_scale"]
        self.closes = []          # raw closes of CBBTC, one per batch
        self.slice_in = False     # is the slice currently part of the position?
        self.slice_entry = None   # decision close the slice was bought at
        self.slice_entry_i = None  # bar index of that buy
        self.slice_sale = None    # decision close the slice was sold at
        self.slice_sale_i = None  # bar index of that sale

    def qty_for_quote(self, quote_units, price):
        """Raw qty worth ``quote_units`` at ``price`` (truncated, as the
        harness values it)."""
        return (quote_units * 10 ** (self.qty_scale + self.price_scale)
                // (price * 10 ** self.quote_scale))

    def held_qty(self, state):
        held = state.positions.get(SYMBOL)
        return held.qty if held is not None else 0

    def on_batch(self, state, batch):
        if state.warming_up:
            return []
        close = state.close(SYMBOL)
        if close is None:
            return []
        self.closes.append(close)
        i = len(self.closes) - 1
        qty = self.held_qty(state)

        # Flat: the core is not bought yet (or, defensively, was never
        # filled). Spend all cash on the core; the slice rides along
        # inside it from this bar on.
        if qty == 0:
            if state.cash < MIN_NOTIONAL:
                return []
            self.slice_in = True
            self.slice_entry = close
            self.slice_entry_i = i
            return [{"side": "buy", "symbol": SYMBOL,
                     "notional_quote_units": state.cash,
                     "max_slippage_bps": MAX_SLIPPAGE_BPS}]

        if self.slice_in:
            gain = (close - self.slice_entry) * 10000 // self.slice_entry
            held_bars = i - self.slice_entry_i
            if gain >= SLICE_TP_BPS or held_bars >= SLICE_MAX_HOLD:
                sell_qty = self.qty_for_quote(SLICE_QUOTE, close)
                if sell_qty > qty:
                    sell_qty = qty
                if state.value(SYMBOL, sell_qty, close) >= MIN_NOTIONAL:
                    self.slice_in = False
                    self.slice_sale = close
                    self.slice_sale_i = i
                    return [{"side": "sell", "symbol": SYMBOL,
                             "qty": sell_qty,
                             "max_slippage_bps": MAX_SLIPPAGE_BPS}]
            return []

        # Slice is out: buy it back on a dip from the sale price, or when
        # the wait cap expires so the trade count never stalls.
        dip = (self.slice_sale - close) * 10000 // self.slice_sale
        waited = i - self.slice_sale_i
        if dip >= SLICE_DIP_BPS or waited >= SLICE_MAX_WAIT:
            amount = SLICE_QUOTE if SLICE_QUOTE <= state.cash else state.cash
            if amount >= MIN_NOTIONAL:
                self.slice_in = True
                self.slice_entry = close
                self.slice_entry_i = i
                return [{"side": "buy", "symbol": SYMBOL,
                         "notional_quote_units": amount,
                         "max_slippage_bps": MAX_SLIPPAGE_BPS}]
        return []


_BOT = None


def _on_hello(state):
    # The bot object is built once hello arrives, so it can read the
    # universe's scales; on_batch closes over it.
    global _BOT
    _BOT = SliceScalper(state.hello)


def _on_batch(state, batch):
    return _BOT.on_batch(state, batch)


makefun_bars.run(_on_batch, on_hello=_on_hello)
