"""Markdown report rendering — 'the numbers are right, and the risk is visible'.

Every report carries: data tier + fetch time, universe composition including
dead-pool count (the survivorship-bias story), the full cost/execution
assumption block, metrics vs buy-and-hold, and the trade log.
"""
from __future__ import annotations

import datetime as _dt

from . import __version__
from .engine import Result

_SPARK = "▁▂▃▄▅▆▇█"


def _sparkline(values: list[float], width: int = 72) -> str:
    if not values:
        return ""
    step = max(1, len(values) // width)
    sampled = values[::step][:width]
    lo, hi = min(sampled), max(sampled)
    if hi == lo:
        return _SPARK[3] * len(sampled)
    return "".join(_SPARK[int((v - lo) / (hi - lo) * (len(_SPARK) - 1))] for v in sampled)


def _pct(x, digits: int = 2) -> str:
    return "n/a" if x is None else f"{x * 100:.{digits}f}%"


def render(res: Result, meta: dict, args, universe: dict | None = None) -> str:
    m = res.metrics
    ts0 = _dt.datetime.fromtimestamp(res.timestamps[0] / 1000, _dt.UTC).strftime("%Y-%m-%d")
    ts1 = _dt.datetime.fromtimestamp(res.timestamps[-1] / 1000, _dt.UTC).strftime("%Y-%m-%d")
    now = _dt.datetime.now(_dt.UTC).strftime("%Y-%m-%dT%H:%M:%SZ")
    L = []
    L.append(f"# Long Tail Backtester — `{args.strategy}` on {meta.get('asset', '?')}")
    L.append("")
    L.append(f"*Generated {now} · longtail-backtester v{__version__} · data tier: **{meta.get('tier', '?')}***")
    L.append("")
    L.append(f"**Window:** {ts0} → {ts1} ({len(res.prices)} bars) · **Initial:** ${res.initial:,.2f} · **Final:** ${m['final_equity']:,.2f}")
    L.append("")

    # --- universe / survivorship ---
    L.append("## Universe & survivorship bias")
    L.append("")
    if universe:
        L.append(f"- Source: {universe.get('source', '?')}")
        L.append(f"- Instruments in universe: **{universe.get('n', '?')}**")
        dead = universe.get("dead")
        if dead is not None:
            L.append(f"- Dead / low-volume instruments **INCLUDED** (no survivorship filter): **{dead}**")
        note = universe.get("note")
        if note:
            L.append(f"- {note}")
    else:
        L.append(f"- Source: {meta.get('source', '?')} (token-level tier)")
        L.append("- Note: pool-level universe with dead-pool inclusion activates with COINGECKO_API_KEY (pro onchain tier). See README.")
    L.append("")

    # --- assumptions ---
    L.append("## Assumptions (read before trusting any number)")
    L.append("")
    L.append(f"- Costs: **{res.fee_bps:.1f} bps fee + {res.slippage_bps:.1f} bps slippage** per side (buys at px·(1+c), sells at px·(1−c), c = combined)")
    L.append("- Execution: signal at bar *i* close → filled at bar *i+1* close (one-bar delay; no lookahead)")
    L.append("- Sizing: 100% of equity per position; long/flat only; no leverage, no shorting, no borrowing")
    L.append("- A position still open at the end of data is force-closed at the final bar (marked `end-of-data`)")
    gaps = (universe or {}).get("gaps")
    L.append(f"- Data gaps: {gaps if gaps else 'none detected in fetched series'}")
    L.append("")

    # --- results ---
    L.append("## Results")
    L.append("")
    L.append("| Metric | Value |")
    L.append("|---|---|")
    L.append(f"| Total return | **{_pct(m['total_return'])}** |")
    L.append(f"| Buy & hold (same window) | {_pct(m['buy_hold_return'])} |")
    L.append(f"| Max drawdown | {_pct(m['max_drawdown'])} |")
    L.append(f"| Sharpe (annualized, rf=0) | {m['sharpe']:.2f} |")
    L.append(f"| Trades (closed) | {m['n_trades']} |")
    L.append(f"| Win rate | {_pct(m['win_rate'], 1)} |")
    L.append(f"| Avg trade P&L | {_pct(m['avg_trade_pct'])} |")
    L.append(f"| Time in market | {_pct(m['exposure'], 1)} |")
    L.append("")
    L.append("Equity curve:")
    L.append("")
    L.append("```")
    L.append(_sparkline(res.equity))
    L.append("```")
    L.append("")

    # --- trades ---
    L.append("## Trade log")
    L.append("")
    if res.trades:
        L.append("| # | Entry (UTC) | Entry px | Exit (UTC) | Exit px | P&L | Reason |")
        L.append("|---|---|---|---|---|---|---|")
        for k, t in enumerate(res.trades[:25], 1):
            ein = _dt.datetime.fromtimestamp(res.timestamps[t.entry_i] / 1000, _dt.UTC).strftime("%m-%d %H:%M")
            eout = _dt.datetime.fromtimestamp(res.timestamps[t.exit_i] / 1000, _dt.UTC).strftime("%m-%d %H:%M") if t.exit_i is not None else "—"
            L.append(f"| {k} | {ein} | {t.entry_px:,.6g} | {eout} | {t.exit_px:,.6g} | {_pct(t.pnl_pct)} | {t.reason} |")
        if len(res.trades) > 25:
            L.append(f"| … | {len(res.trades) - 25} more trades omitted | | | | | |")
    else:
        L.append("No trades triggered — the strategy never satisfied its entry condition in this window/universe.")
    L.append("")

    # --- attribution ---
    L.append("## Attribution & disclaimer")
    L.append("")
    L.append("Market data: [CoinGecko API](https://www.coingecko.com/en/api) — attribution per the [CoinGecko attribution guide](https://brand.coingecko.com/resources/attribution-guide).")
    L.append("")
    L.append("*Backtest results are simulated, net of the stated fee/slippage assumptions, and are **not financial advice**. Past simulated performance does not predict future results. Slippage in live DEX execution depends on pool depth at trade time and can exceed the modeled assumption.*")
    return "\n".join(L)
