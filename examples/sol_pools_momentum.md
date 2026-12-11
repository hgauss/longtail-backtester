# Long Tail Backtester — `momentum` across 20 Solana pools (mint So1111111111…)

*Generated 2026-12-11T01:30:17Z · v0.1.0 · data tier: **pro** · dead/low-volume pools INCLUDED: **0** (threshold $1,000 24h volume)*

## Per-pool results (equal treatment, no survivorship filter)

| Pool | TF | Bars | Dead? | Return | MaxDD | Sharpe | Trades | Win% |
|---|---|---|---|---|---|---|---|---|
| MONERO / SOL | hour | 78 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |
| MONERO / SOL | hour | 19 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |
| MONERO / SOL | hour | 44 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |
| SOL / USDC | day | 100 | no | -7.20% | 11.08% | -1.49 | 1 | 0% |
| USOV / SOL | hour | 12 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |
| ACR / SOL | hour | 18 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |
| QBTC / SOL | minute | 15 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |
| MONERO / SOL | — | — | no | — | — | — | — | too young / no OHLCV |
| SOL / USDC | day | 100 | no | -7.20% | 10.74% | -1.51 | 1 | 0% |
| KAS / SOL | hour | 11 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |
| SOL / USDC | day | 100 | no | -7.46% | 10.98% | -1.59 | 1 | 0% |
| ZEC / SOL | day | 100 | no | -39.91% | 43.48% | -4.17 | 3 | 33% |
| WETH / SOL | day | 100 | no | -8.18% | 8.46% | -2.72 | 1 | 0% |
| SOL / USDC | day | 100 | no | -7.20% | 10.73% | -1.55 | 1 | 0% |
| NEURABOOK / SOL | — | — | no | — | — | — | — | too young / no OHLCV |
| WBTC / SOL | day | 100 | no | -6.68% | 6.68% | -2.90 | 1 | 0% |
| DOOMSDAY / SOL | minute | 25 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |
| SOL / USDC | day | 100 | no | -7.45% | 10.90% | -1.61 | 1 | 0% |
| cbBTC / SOL | day | 100 | no | -6.37% | 6.37% | -3.03 | 1 | 0% |
| IOTA / SOL | hour | 14 | no | 0.00% | 0.00% | 0.00 | 0 | 0% |

**Equal-weight mean return across 18 backtestable pools:** -5.43% · total trades: 11

*Every pool CoinGecko returns for the mint is included — young pools on hour/minute bars, dead pools if any — with no filtering. Strategies that look good only on survivors look different here.*

## Assumptions

- Costs: 25.0 bps fee + 10.0 bps slippage per side; one-bar-delayed execution at close; 100% equity, long/flat.
- Universe = every pool CoinGecko returns for the mint (dead included). Dead = 24h volume < $1,000.
- Timeframe escalates day → hour → minute until ≥10 bars exist (young pools); bars/year annualized accordingly.
- Market data: CoinGecko API (attribution: brand.coingecko.com/resources/attribution-guide). Not financial advice.
