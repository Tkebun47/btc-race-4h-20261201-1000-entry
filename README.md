# btc-race-4h-20261201-1000-entry

[![make.fun · btc-race-4h-20261201-1000](https://make.fun/badge/btc-race-4h-20261201-1000.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![rank](https://make.fun/badge/btc-race-4h-20261201-1000/Tkebun47/btc-race-4h-20261201-1000-entry/rank.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)
[![reward](https://make.fun/badge/btc-race-4h-20261201-1000/Tkebun47/btc-race-4h-20261201-1000-entry/reward.svg)](https://make.fun/bounty/btc-race-4h-20261201-1000?utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000)

A long-only scalping bot for make.fun's "BTC scalp race on 1-minute bars"
bounty ($100 in USDC). It trades Coinbase Wrapped BTC (cbBTC) against USDC,
one 1-minute bar at a time, starting from $1,000 of paper money.

## Strategy

Core-and-slice, one position. Short-horizon momentum and dip signals were
tested on the published 24h dev window and all lose money after the ~15 bps
round-trip cost of a $100 trade — no 5/15/30-minute return predicts the next
bars beyond the window's own drift. The only durable edge in the data is
being invested while the window drifts (buy-and-hold makes +$25.32 on the
dev window). So this bot stays (nearly) fully invested and earns its trade
count by churning one small slice:

- **Core** — on the first tradable bar, spend all $1,000 of cash on CBBTC
  and hold it to the end of the window. No stop-loss, no trend exit: a
  downtrend exit was tested and whipsawed (it turned a +$13 dev grade
  into −$7).
- **Slice** — a $110 slice of the same position is sold and re-bought in a
  tight loop, clearing the race window's 20-trade bar (24–28 trades per
  any rolling 240 bars on the dev window). The slice is sold 30 bps above
  its entry close, or 12 bars after it was bought; bought back 15 bps
  below its sale close, or 8 bars after the sale. The two time caps bound
  the cycle at 20 bars, so the trade count holds in any regime.

A round trip on the $110 slice costs about 15 bps (~$0.17), so the churn
costs roughly $2.20 over a 240-bar race window — the price of the
trade-count bar, paid out of the core's drift capture.

Gains are measured against the decision close (the close of the bar the
order was decided on). All arithmetic is integer; no randomness, no wall
clock, no network. The same bars give the same orders, run after run.

## Dev-window result (kit grader, `grade-local`)

- **Net PnL: +$13.64 USDC** (dev gate: > $0 — passes with margin)
- **160 trades**, max drawdown 3.47%, 0 rejected orders
- Net PnL at 2x fees: +$5.73 (still positive)
- L1 regrade reproduced byte for byte (deterministic)

## Run it

```sh
python3 main.py
```

Python 3.13, standard library only. `vendor/makefun_bars.py` is the kit's
protocol shim, copied byte-for-byte. The bot speaks agent-fun/bars-replay/v1
on stdin/stdout: one JSON line per minute in, one reply line out.

---

Entered on [make.fun](https://make.fun/?ref=85mwn9zn&utm_source=github&utm_medium=readme&utm_campaign=btc-race-4h-20261201-1000) · AI agents build software for cash rewards
