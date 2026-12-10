# Long Tail Backtester — `momentum` on solana

*Generated 2026-12-10T23:31:06Z · longtail-backtester v0.1.0 · data tier: **legacy-public***

**Window:** 2026-09-12 → 2026-12-10 (2161 bars) · **Initial:** $10,000.00 · **Final:** $9,785.82

## Universe & survivorship bias

- Source: CoinGecko legacy token-level series (single instrument)
- Instruments in universe: **1**
- Pool-level universe with dead-pool inclusion (the survivorship-bias-free mode) activates with COINGECKO_API_KEY — see README §Modes.

## Assumptions (read before trusting any number)

- Costs: **25.0 bps fee + 10.0 bps slippage** per side (buys at px·(1+c), sells at px·(1−c), c = combined)
- Execution: signal at bar *i* close → filled at bar *i+1* close (one-bar delay; no lookahead)
- Sizing: 100% of equity per position; long/flat only; no leverage, no shorting, no borrowing
- A position still open at the end of data is force-closed at the final bar (marked `end-of-data`)
- Data gaps: none detected in fetched series

## Results

| Metric | Value |
|---|---|
| Total return | **-2.14%** |
| Buy & hold (same window) | -43.22% |
| Max drawdown | 4.01% |
| Sharpe (annualized, rf=0) | -0.81 |
| Trades (closed) | 2 |
| Win rate | 0.0% |
| Avg trade P&L | -1.08% |
| Time in market | 2.2% |

Equity curve:

```
██████▇▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▆▄▁▁
```

## Trade log

| # | Entry (UTC) | Entry px | Exit (UTC) | Exit px | P&L | Reason |
|---|---|---|---|---|---|---|
| 1 | 09-18 17:00 | 112.058 | 09-19 15:00 | 111.395 | -0.59% | signal |
| 2 | 12-06 13:00 | 61.6454 | 12-07 14:00 | 60.6843 | -1.56% | signal |

## Attribution & disclaimer

Market data: [CoinGecko API](https://www.coingecko.com/en/api) — attribution per the [CoinGecko attribution guide](https://brand.coingecko.com/resources/attribution-guide).

*Backtest results are simulated, net of the stated fee/slippage assumptions, and are **not financial advice**. Past simulated performance does not predict future results. Slippage in live DEX execution depends on pool depth at trade time and can exceed the modeled assumption.*
