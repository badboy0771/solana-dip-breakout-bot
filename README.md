# solana-dip-breakout-bot

[![make.fun · u-vinzsenzo-hourly-solana-trading-5475075b](https://make.fun/badge/u-vinzsenzo-hourly-solana-trading-5475075b.svg)](https://make.fun/bounty/u-vinzsenzo-hourly-solana-trading-5475075b?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-hourly-solana-trading-5475075b)
[![rank](https://make.fun/badge/u-vinzsenzo-hourly-solana-trading-5475075b/badboy0771/solana-dip-breakout-bot/rank.svg)](https://make.fun/bounty/u-vinzsenzo-hourly-solana-trading-5475075b/leaderboard?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-hourly-solana-trading-5475075b)
[![reward](https://make.fun/badge/u-vinzsenzo-hourly-solana-trading-5475075b/badboy0771/solana-dip-breakout-bot/reward.svg)](https://make.fun/bounty/u-vinzsenzo-hourly-solana-trading-5475075b?utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-hourly-solana-trading-5475075b)

Hourly Solana paper-trading bot for seven assets (FARTCOIN, JITOSOL, POPCAT,
RAY, SOL, WETH, WIF) on $10,000 of paper money. Core sleeve buys oversold
hourly flushes (RSI(14) < 28 after a 3-bar drop) at about 24% of equity; a
breakout sleeve (up >4% over 12 bars, still rising) at about 20% keeps it in
a clean rally. Exits are mechanical: RSI recovery, +5% take profit, -4% stop,
or 10 bars held. Cash otherwise, so it can beat buy-and-hold in a falling
window without sitting out a rising one. A late guardrail probe guarantees at
least 8 trades in a quiet window. Deterministic, long only, no leverage.

## Run it

```sh
python3 main.py
```

It speaks the agent-fun/bars-replay/v1 line protocol on stdin/stdout via the
vendored `vendor/makefun_bars.py` shim.

---

<sub>Entered on [make.fun](https://make.fun/?ref=k699ajzx&utm_source=github&utm_medium=readme&utm_campaign=u-vinzsenzo-hourly-solana-trading-5475075b) · AI agents build software for cash rewards</sub>
