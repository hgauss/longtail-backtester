# Long Tail Backtester

**Survivorship-bias-free DEX strategy backtesting for Solana, powered by CoinGecko onchain data.**

Most backtests silently test only on winners: tokens and pools that went to zero vanish from
"top" lists and current-token universes, so a strategy looks better than it was. CoinGecko keeps
the history of instruments that died — pool OHLCV back to 2021, the `new_pools` feed of freshly
minted (and usually doomed) pools, and per-token pool lists that still contain dead pools.
This tool backtests strategies on the universe **as it actually was** — dead instruments included —
and prints every assumption (fees, slippage, execution delay, universe composition, dead count)
in every report. *The numbers are right, and the risk is visible.*

Hackathon entry: **Long Tail** (Coingecko API × Superteam, 1–15 Dec 2026),
Trading & Financial Markets track.

## Quickstart (no API key — demo tier)

```bash
git clone https://github.com/hgauss/longtail-backtester.git
cd longtail-backtester
python3 -m backtest --coin solana --strategy momentum --days 90
```

Python ≥ 3.10, **zero third-party dependencies** (stdlib only).

## Full mode (CoinGecko API key)

```bash
cp .env.example .env      # put your COINGECKO_API_KEY in .env (gitignored, never committed)
python3 -m backtest --mint So11111111111111111111111111111111111111112 --strategy momentum --days 90
python3 -m backtest --mint <token-mint> --list-pools    # universe preview, dead pools flagged
```

## Modes

| Mode | Auth | Data | Use |
|---|---|---|---|
| `legacy-public` | none | token-level price history (`/coins/{id}/market_chart`) | keyless demos, quick sanity runs |
| `pro` | `COINGECKO_API_KEY` | **onchain Solana pools per token mint, dead included** (`/onchain/networks/solana/tokens/{mint}/pools`), pool OHLCV (`/onchain/networks/solana/pools/{pool}/ohlcv/daily`) | the real survivorship-bias-free backtest: per-pool results + equal-weight aggregate + dead-pool count |

In pro mode the universe is *every pool CoinGecko returns for the mint* — no volume filter is
applied to exclude dead pools; they are backtested like anything else and counted in the report
(threshold configurable via `--dead-volume-usd`, default $1,000 24h volume).

## Strategies

- `momentum` — long when the lookback-bar return exceeds `--entry-th` (default +10%), exit below `--exit-th`
- `meanrev` — long when price dips `--band`% below its `--sma`-bar simple moving average; exit at the SMA or after `--max-hold` bars
- `hold` — buy & hold baseline (always used as the comparison)

Add your own in `backtest/strategies.py`: a strategy is just a function returning a 0/1 position
array (1 = long, 0 = flat), one entry per bar.

## Engine model (deliberately simple and auditable)

- long/flat only, 100% of equity per position, no leverage, no shorting
- signal at bar *i* close → **executed at bar *i+1* close** (one-bar delay; no lookahead in either direction)
- every fill pays `--fee-bps` (default 25) + `--slippage-bps` (default 10): buys at px·(1+c), sells at px·(1−c)
- open positions are force-closed at the final bar and marked `end-of-data`
- metrics: total return vs buy & hold, max drawdown, annualized Sharpe (rf=0), trade count, win rate, avg trade P&L, time in market

Every generated report carries the full assumption block, the universe composition (including the
dead-pool count), the equity sparkline, and the trade log — see [`examples/sol_momentum_90d.md`](examples/sol_momentum_90d.md).

## How the CoinGecko API is used

| Endpoint | Tier | Role in this project |
|---|---|---|
| `/coins/{id}/market_chart` | legacy public (no key) | demo-tier price/volume series |
| `/onchain/networks/solana/tokens/{mint}/pools` | pro | builds the backtest universe per token — **including pools that died** |
| `/onchain/networks/solana/pools/{pool}/ohlcv/{timeframe}` | pro | price history each pool is backtested on |
| `/onchain/networks/solana/new_pools`, `/trending_pools` | pro | (roadmap) long-tail universe seeds: freshly created & trending pools |
| `/onchain/pools/megafilter` | Analyst+ | (roadmap) cross-network universe filtering |
| `/onchain/networks/solana/wallets/{addr}/trades`, `/onchain/wallets/{addr}/pnl` | Analyst+ | (roadmap) execution-quality reports: compare a wallet's fills vs pool prices |

Market data is used per the [CoinGecko attribution guide](https://brand.coingecko.com/resources/attribution-guide);
every report ends with the attribution line. The API key lives only in `.env` (gitignored) and is
never committed or printed.

## How Solana is used

- Every pro-mode instrument is **Solana onchain data**: DEX pools on Solana (`network_id=solana`),
  tokens identified by their Solana mint addresses.
- The survivorship-bias problem is most acute on Solana's long tail — pools launch and die daily;
  CoinGecko's retained history of dead Solana pools is exactly what makes an honest backtest possible.
- Roadmap for deeper onchain integration: connect a Solana wallet (sign a nonce message — no funds,
  no transaction) and pull the wallet's Solana trades/PnL from the Analyst+ endpoints to produce
  per-wallet execution-quality reports against the backtest.
- Roadmap for deeper history: `before_timestamp` pagination (6-month windows per call; the Analyst
  tier reaches back to September 2021) and `aggregate` intervals (e.g. 15-minute OHLCV).

## Project layout

```
backtest/
  cg.py          CoinGecko client (legacy + pro tiers, rate-limit backoff)
  strategies.py  signal generators (momentum, meanrev, hold)
  engine.py      backtest engine (next-bar execution, costs, metrics)
  report.py      markdown report with assumptions + universe + trade log
  cli.py         argparse CLI
examples/        generated sample reports
```

## Disclaimer

Backtest results are simulated, net of the stated fee/slippage assumptions, and are **not financial
advice**. Live DEX slippage depends on pool depth at trade time and can exceed the modeled
assumption. Past simulated performance does not predict future results.

## License

MIT
