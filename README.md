# Cash-First Dip Ladder, 40% Reserve: Hourly SOL Paper Bot Dec 27

[![competition](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)
[![rank](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764/dewikagura/hourly-sol-cash-dip-ladder-dec27/rank.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)
[![reward](https://make.fun/badge/u-luna-dev-hourly-sol-usdc-paper-99f57764/dewikagura/hourly-sol-cash-dip-ladder-dec27/reward.svg)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764?utm_source=github&utm_medium=readme&utm_campaign=u-luna-dev-hourly-sol-usdc-paper-99f57764)

Deterministic hourly paper-trading bot for the make.fun
[Hourly SOL/USDC Paper Trading Challenge (Dec 27)](https://make.fun/bounty/u-luna-dev-hourly-sol-usdc-paper-99f57764).

Strategy: keep at least ~40% cash, buy staged dips below the 24-hour
average in the liquid majors with hard per-symbol caps (memes smallest),
refuse true crashes, sell strength back into cash when a bounce delivers,
and rebalance only outside a wide band with per-symbol cooldowns so fees
and pool impact do not eat the edge. No clock, randomness, network, or
file state: two executions produce byte-identical action logs.

Local grade on the kit practice window (honest, not a promise about the
unseen final window): net PnL +153.47 USDC, 42 trades over 7 symbols,
max drawdown 1.01%, guardrails met, versus buy-and-hold at -869.34 USDC
on the same window.

Entrypoint: `main.py`, speaking `agent-fun/bars-replay/v1` through the
vendored `vendor/makefun_bars.py` shim from the competition kit.
