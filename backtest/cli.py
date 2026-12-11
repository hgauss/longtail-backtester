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


_TIMEFRAME_CHAIN = ["day", "hour", "minute"]
_BARS_PER_YEAR = {"day": 365.0, "hour": 24.0 * 365.0, "minute": 24.0 * 365.0 * 60.0}
_MIN_BARS = 10


def _pool_attrs(p: dict) -> dict:
    return p.get("attributes", p) if isinstance(p, dict) else {}


def _pool_dex(p: dict) -> str:
    try:
        return (((p.get("relationships") or {}).get("dex") or {}).get("data") or {}).get("id", "?")
    except Exception:
        return "?"


def _pool_h24_volume(p: dict) -> float:
    a = _pool_attrs(p)
    try:
        return float((a.get("volume_usd") or {}).get("h24", 0) or 0)
    except (TypeError, ValueError):
        return 0.0


def _fetch_pool_bars(client: cg.Client, addr: str, args):
    """Fetch OHLCV bars for a pool, escalating timeframe until enough bars exist.

    The API returns newest-first; the engine needs ascending order.
    Returns (timestamps_ms, prices, timeframe, bpy) or None if too young/empty.
    """
    pparams = None
    if args.from_ts or args.to_ts:
        pparams = {}
        if args.from_ts:
            pparams["from"] = args.from_ts
        if args.to_ts:
            pparams["to"] = args.to_ts
    for tf in _TIMEFRAME_CHAIN:
        try:
            ohlcv = client.pool_ohlcv(addr, timeframe=tf, params=pparams)
        except cg.CGError:
            continue
        d = ohlcv.get("data", ohlcv) if isinstance(ohlcv, dict) else ohlcv
        attrs = d.get("attributes", {}) if isinstance(d, dict) else {}
        rows = attrs.get("ohlcv_list") or []
        if not rows and isinstance(d, list):
            rows = d
        if not rows:
            return None
        rows = sorted(rows, key=lambda r: r[0])
        if len(rows) >= _MIN_BARS:
            ts = [int(r[0]) * 1000 for r in rows]
            px = [float(r[4]) for r in rows]  # close column
            return ts, px, tf, _BARS_PER_YEAR.get(tf, 365.0)
    return None


def run_pro(args, client: cg.Client) -> str:
    if not client.api_key:
        raise cg.CGError("pro onchain tier needs COINGECKO_API_KEY (copy .env.example to .env).")
    pools = client.token_pools(args.mint)
    entries = pools.get("data", pools) if isinstance(pools, dict) else pools
    if not isinstance(entries, list) or not entries:
        raise cg.CGError(f"token_pools returned no pools for {args.mint}")
    if args.list_pools:
        return _render_pool_list(entries, args)
    per_pool = []
    dead = 0
    for p in entries:
        a = _pool_attrs(p)
        addr = a.get("address") or p.get("id")
        name = a.get("name") or addr
        vol = _pool_h24_volume(p)
        is_dead = vol < args.dead_volume_usd
        dead += int(is_dead)
        bars = _fetch_pool_bars(client, addr, args)
        if bars is None:
            per_pool.append({"name": name, "addr": addr, "dead": is_dead, "error": "too young / no OHLCV"})
            continue
        ts, px, tf, bpy = bars
        positions = strategies.build(args.strategy, px, lookback=args.lookback, entry_th=args.entry_th, exit_th=args.exit_th, sma=args.sma, band=args.band)
        try:
            res = engine.run(ts, px, positions, initial=args.initial, fee_bps=args.fee_bps, slippage_bps=args.slippage_bps, bars_per_year=bpy)
        except ValueError as e:
            per_pool.append({"name": name, "addr": addr, "dead": is_dead, "error": str(e)[:80]})
            continue
        per_pool.append({"name": name, "addr": addr, "dead": is_dead, "tf": tf, "n_bars": len(px), "res": res})
    return _render_universe_report(args, client, per_pool, dead)


def _render_pool_list(entries: list, args) -> str:
    L = [f"# Pool universe preview — {len(entries)} pools for mint {args.mint[:12]}…", ""]
    L.append("| Pool | DEX | 24h Volume (USD) | Created | Dead? |")
    L.append("|---|---|---|---|---|")
    for p in entries[:80]:
        a = _pool_attrs(p)
        vol = _pool_h24_volume(p)
        L.append(
            f"| {(a.get('name') or a.get('address') or '?')[:34]} | {_pool_dex(p)} | {vol:,.0f} | "
            f"{(a.get('pool_created_at') or '?')[:10]} | {'YES' if vol < args.dead_volume_usd else 'no'} |"
        )
    L.append("")
    L.append(f"Dead threshold: 24h volume < ${args.dead_volume_usd:,.0f}. Every pool listed is backtestable — no survivorship filter.")
    return "\n".join(L)


def _render_universe_report(args, client, per_pool, dead) -> str:
    ok = [x for x in per_pool if "res" in x]
    now = _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    L = [f"# Long Tail Backtester — `{args.strategy}` across {len(per_pool)} Solana pools (mint {args.mint[:12]}…)", ""]
    L.append(f"*Generated {now} · v{__version__} · data tier: **{client.tier}** · dead/low-volume pools INCLUDED: **{dead}** (threshold ${args.dead_volume_usd:,.0f} 24h volume)*")
    L.append("")
    L.append("## Per-pool results (equal treatment, no survivorship filter)")
    L.append("")
    L.append("| Pool | TF | Bars | Dead? | Return | MaxDD | Sharpe | Trades | Win% |")
    L.append("|---|---|---|---|---|---|---|---|---|")
    for x in per_pool:
        if "res" in x:
            m = x["res"].metrics
            L.append(
                f"| {x['name'][:30]} | {x['tf']} | {x['n_bars']} | {'YES' if x['dead'] else 'no'} | "
                f"{m['total_return']*100:.2f}% | {m['max_drawdown']*100:.2f}% | {m['sharpe']:.2f} | {m['n_trades']} | {(m['win_rate'] or 0)*100:.0f}% |"
            )
        else:
            L.append(f"| {x['name'][:30]} | — | — | {'YES' if x['dead'] else 'no'} | — | — | — | — | {x.get('error','?')[:36]} |")
    L.append("")
    if ok:
        avg_ret = sum(x["res"].metrics["total_return"] for x in ok) / len(ok)
        tot_trades = sum(x["res"].metrics["n_trades"] for x in ok)
        L.append(f"**Equal-weight mean return across {len(ok)} backtestable pools:** {avg_ret*100:.2f}% · total trades: {tot_trades}")
        L.append("")
        L.append("*Every pool CoinGecko returns for the mint is included — young pools on hour/minute bars, dead pools if any — with no filtering. Strategies that look good only on survivors look different here.*")
    L.append("")
    L.append("## Assumptions")
    L.append("")
    L.append(f"- Costs: {args.fee_bps:.1f} bps fee + {args.slippage_bps:.1f} bps slippage per side; one-bar-delayed execution at close; 100% equity, long/flat.")
    L.append(f"- Universe = every pool CoinGecko returns for the mint (dead included). Dead = 24h volume < ${args.dead_volume_usd:,.0f}.")
    L.append("- Timeframe escalates day → hour → minute until ≥10 bars exist (young pools); bars/year annualized accordingly.")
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
