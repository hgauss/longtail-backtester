"""CLI entry point.

Keyless demo (legacy token-level tier):
    python -m backtest --coin solana --strategy momentum --days 90

Full mode (pro onchain tier, needs COINGECKO_API_KEY):
    python -m backtest --mint So1111...112 --strategy momentum --days 90
    python -m backtest --mint <mint> --list-pools        # show universe incl. dead pools
"""
from __future__ import annotations

import argparse
import datetime as _dt
import sys

from . import __version__, cg, engine, report, strategies


def _bars_per_year(n_bars: int, days: int) -> float:
    # CoinGecko market_chart: days<=90 -> ~hourly, 90<days<=365 -> daily
    if n_bars > days * 3:
        return 24.0 * 365.0
    return 365.0


def run_legacy(args, client: cg.Client) -> str:
    chart = client.market_chart(args.coin, days=args.days)
    prices_series = chart.get("prices") or []
    if len(prices_series) < 10:
        raise cg.CGError(f"legacy market_chart returned too few points for '{args.coin}' ({len(prices_series)})")
    timestamps = [p[0] for p in prices_series]
    prices = [float(p[1]) for p in prices_series]
    bpy = _bars_per_year(len(prices), args.days)
    positions = strategies.build(args.strategy, prices, lookback=args.lookback, entry_th=args.entry_th, exit_th=args.exit_th, sma=args.sma, band=args.band)
    res = engine.run(timestamps, prices, positions, initial=args.initial, fee_bps=args.fee_bps, slippage_bps=args.slippage_bps, bars_per_year=bpy)
    meta = {
        "asset": args.coin,
        "tier": client.tier,
        "source": f"CoinGecko legacy /coins/{args.coin}/market_chart (days={args.days})",
    }
    universe = {
        "source": "CoinGecko legacy token-level series (single instrument)",
        "n": 1,
        "note": "Pool-level universe with dead-pool inclusion (the survivorship-bias-free mode) activates with COINGECKO_API_KEY — see README §Modes.",
    }
    return report.render(res, meta, args, universe)


def run_pro(args, client: cg.Client) -> str:
    if not client.api_key:
        raise cg.CGError("pro onchain tier needs COINGECKO_API_KEY (copy .env.example to .env).")
    if args.list_pools:
        pools = client.token_pools(args.mint)
        return _render_pool_list(pools)
    # universe: every pool CoinGecko returns for the mint — including dead ones
    pools = client.token_pools(args.mint)
    entries = pools.get("data", pools) if isinstance(pools, dict) else pools
    if not isinstance(entries, list) or not entries:
        raise cg.CGError(f"token_pools returned no pools for {args.mint}")
    per_pool = []
    dead = 0
    for p in entries:
        addr = p.get("address") or p.get("id") or p.get("pool_address")
        name = p.get("name") or addr
        vol = p.get("volume_usd") or p.get("vol24h") or p.get("volume_24h") or 0
        try:
            vol = float(vol)
        except (TypeError, ValueError):
            vol = 0.0
        is_dead = vol < args.dead_volume_usd
        dead += int(is_dead)
        try:
            pparams = None
            if args.from_ts or args.to_ts:
                pparams = {}
                if args.from_ts:
                    pparams["from"] = args.from_ts
                if args.to_ts:
                    pparams["to"] = args.to_ts
            ohlcv = client.pool_ohlcv(addr, timeframe="daily", params=pparams)
            rows = ohlcv.get("data", []) if isinstance(ohlcv, dict) else ohlcv
            ts = [r[0] for r in rows]
            px = [float(r[4]) for r in rows]  # close column
        except cg.CGError as e:
            per_pool.append({"name": name, "addr": addr, "dead": is_dead, "error": str(e)[:120]})
            continue
        if len(px) < 10:
            per_pool.append({"name": name, "addr": addr, "dead": is_dead, "error": "too few bars"})
            continue
        positions = strategies.build(args.strategy, px, lookback=args.lookback, entry_th=args.entry_th, exit_th=args.exit_th, sma=args.sma, band=args.band)
        res = engine.run(ts, px, positions, initial=args.initial, fee_bps=args.fee_bps, slippage_bps=args.slippage_bps, bars_per_year=365.0)
        per_pool.append({"name": name, "addr": addr, "dead": is_dead, "res": res})
    return _render_universe_report(args, client, per_pool, dead)


def _render_pool_list(pools) -> str:
    entries = pools.get("data", pools) if isinstance(pools, dict) else pools
    L = [f"# Pools for token (universe preview) — {len(entries) if isinstance(entries, list) else '?'} pools", ""]
    if isinstance(entries, list):
        L.append("| Pool | DEX | Volume 24h (USD) | Dead? |")
        L.append("|---|---|---|---|")
        for p in entries[:60]:
            vol = p.get("volume_usd") or p.get("vol24h") or p.get("volume_24h") or 0
            L.append(f"| {p.get('name') or p.get('address') or p.get('id')} | {p.get('dex_name') or p.get('dex') or '?'} | {float(vol or 0):,.0f} | {'YES' if float(vol or 0) < 1000 else 'no'} |")
    return "\n".join(L)


def _render_universe_report(args, client, per_pool, dead) -> str:
    ok = [x for x in per_pool if "res" in x]
    now = _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    L = [f"# Long Tail Backtester — `{args.strategy}` across {len(per_pool)} Solana pools (mint {args.mint[:10]}…)", ""]
    L.append(f"*Generated {now} · v{__version__} · data tier: **{client.tier}** · dead/low-volume pools INCLUDED: **{dead}** (threshold ${args.dead_volume_usd:,.0f} 24h volume)*")
    L.append("")
    L.append("## Per-pool results (equal treatment, no survivorship filter)")
    L.append("")
    L.append("| Pool | Dead? | Return | MaxDD | Sharpe | Trades | Win% |")
    L.append("|---|---|---|---|---|---|---|")
    for x in per_pool:
        if "res" in x:
            m = x["res"].metrics
            L.append(f"| {x['name'][:34]} | {'YES' if x['dead'] else 'no'} | {m['total_return']*100:.2f}% | {m['max_drawdown']*100:.2f}% | {m['sharpe']:.2f} | {m['n_trades']} | {(m['win_rate'] or 0)*100:.0f}% |")
        else:
            L.append(f"| {x['name'][:34]} | {'YES' if x['dead'] else 'no'} | — | — | — | — | error: {x.get('error','?')[:40]} |")
    L.append("")
    if ok:
        avg_ret = sum(x["res"].metrics["total_return"] for x in ok) / len(ok)
        L.append(f"**Equal-weight mean return across {len(ok)} pools:** {avg_ret*100:.2f}%")
    L.append("")
    L.append("## Assumptions")
    L.append("")
    L.append(f"- Costs: {args.fee_bps:.1f} bps fee + {args.slippage_bps:.1f} bps slippage per side; one-bar-delayed execution at close; 100% equity, long/flat.")
    L.append(f"- Universe = every pool CoinGecko returns for the mint, dead pools included (no survivorship filter). Dead = 24h volume < ${args.dead_volume_usd:,.0f}.")
    L.append("- Market data: CoinGecko API (attribution: brand.coingecko.com/resources/attribution-guide). Not financial advice.")
    return "\n".join(L)


def main(argv=None):
    ap = argparse.ArgumentParser(prog="longtail-backtester", description="Survivorship-bias-free DEX strategy backtester for Solana (CoinGecko data).")
    src = ap.add_mutually_exclusive_group(required=True)
    src.add_argument("--coin", help="legacy CoinGecko coin id (keyless demo tier), e.g. solana")
    src.add_argument("--mint", help="Solana token mint address (pro onchain tier; needs COINGECKO_API_KEY)")
    ap.add_argument("--strategy", choices=["momentum", "meanrev", "hold"], default="momentum")
    ap.add_argument("--days", type=int, default=90)
    ap.add_argument("--lookback", type=int, default=20)
    ap.add_argument("--entry-th", type=float, default=0.10)
    ap.add_argument("--exit-th", type=float, default=0.0)
    ap.add_argument("--sma", type=int, default=30)
    ap.add_argument("--band", type=float, default=0.15)
    ap.add_argument("--fee-bps", type=float, default=25.0, help="per-side fee in basis points (default 25)")
    ap.add_argument("--slippage-bps", type=float, default=10.0, help="per-side slippage in basis points (default 10)")
    ap.add_argument("--initial", type=float, default=10_000.0)
    ap.add_argument("--dead-volume-usd", type=float, default=1_000.0, help="24h volume below which a pool counts as dead (pro mode)")
    ap.add_argument("--from", dest="from_ts", type=int, default=None)
    ap.add_argument("--to", dest="to_ts", type=int, default=None)
    ap.add_argument("--list-pools", action="store_true", help="pro mode: print the pool universe (incl. dead) and exit")
    ap.add_argument("--out", default=None, help="also write the markdown report to this path")
    ap.add_argument("--version", action="version", version=f"longtail-backtester {__version__}")
    args = ap.parse_args(argv)

    client = cg.Client()
    try:
        if args.mint:
            md = run_pro(args, client)
        else:
            md = run_legacy(args, client)
    except cg.CGError as e:
        print(f"error: {e}", file=sys.stderr)
        return 2
    print(md)
    if args.out:
        import os
        d = os.path.dirname(args.out)
        if d:
            os.makedirs(d, exist_ok=True)
        with open(args.out, "w", encoding="utf-8") as f:
            f.write(md + "\n")
        print(f"\n[saved to {args.out}]", file=sys.stderr)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
