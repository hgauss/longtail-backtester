"""Backtest engine — next-bar execution, explicit costs, honest metrics.

Model (deliberately simple and auditable):
  * long/flat only, 100% of equity per position, no leverage, no shorting
  * a position signaled at bar i is executed at bar i+1's close
    (one-bar delay; no lookahead in either direction)
  * every fill pays (fee_bps + slippage_bps) — buys at px*(1+cost),
    sells at px*(1-cost); both components are reported, never hidden
  * equity is marked to the bar's close while a position is held
"""
from __future__ import annotations

from dataclasses import dataclass, field


@dataclass
class Trade:
    entry_i: int
    entry_px: float
    exit_i: int | None
    exit_px: float | None
    reason: str = "open"

    @property
    def pnl_pct(self) -> float | None:
        if self.exit_px is None or self.entry_px in (0, None):
            return None
        return self.exit_px / self.entry_px - 1.0


@dataclass
class Result:
    timestamps: list
    prices: list[float]
    equity: list[float]
    trades: list[Trade]
    initial: float
    fee_bps: float
    slippage_bps: float
    bars_per_year: float
    metrics: dict = field(default_factory=dict)


def run(
    timestamps: list,
    prices: list[float],
    positions: list[int],
    initial: float = 10_000.0,
    fee_bps: float = 25.0,
    slippage_bps: float = 10.0,
    bars_per_year: float = 365.0,
) -> Result:
    n = len(prices)
    if not (len(timestamps) == len(positions) == n):
        raise ValueError("timestamps/prices/positions length mismatch")
    if n < 3:
        raise ValueError("need at least 3 bars")
    cost = (fee_bps + slippage_bps) / 10_000.0

    equity = [0.0] * n
    trades: list[Trade] = []
    eq = initial
    pos = 0
    units = 0.0
    entry_px: float | None = None
    entry_i: int | None = None
    pending: tuple[int, int] | None = None  # (target_pos, signal_bar)

    for i in range(n):
        px = prices[i]
        # 1) execute the order signaled at bar i-1, at this bar's close
        if pending is not None:
            target, _sig = pending
            pending = None
            if target == 1 and pos == 0:
                buy_px = px * (1.0 + cost)
                units = eq / buy_px
                pos = 1
                entry_px = buy_px
                entry_i = i
                eq = units * px
            elif target == 0 and pos == 1:
                sell_px = px * (1.0 - cost)
                eq = units * sell_px
                trades.append(Trade(entry_i, entry_px, i, sell_px, "signal"))
                units = 0.0
                pos = 0
                entry_px = entry_i = None
        # 2) mark equity
        equity[i] = eq if pos == 0 else units * px
        # 3) queue tomorrow's position from today's signal
        if i + 1 < n and positions[i] != pos:
            pending = (positions[i], i)

    # close any open position at the final bar so metrics are complete
    if pos == 1:
        sell_px = prices[-1] * (1.0 - cost)
        eq = units * sell_px
        trades.append(Trade(entry_i, entry_px, n - 1, sell_px, "end-of-data"))
        units = 0.0
        pos = 0
        equity[-1] = eq

    metrics = _metrics(equity, prices, positions, trades, initial, bars_per_year)
    return Result(timestamps, prices, equity, trades, initial, fee_bps, slippage_bps, bars_per_year, metrics)


def _metrics(equity, prices, positions, trades, initial, bars_per_year) -> dict:
    n = len(equity)
    rets = []
    for i in range(1, n):
        if equity[i - 1] > 0:
            rets.append(equity[i] / equity[i - 1] - 1.0)
    total = equity[-1] / initial - 1.0
    peak = float("-inf")
    mdd = 0.0
    for e in equity:
        peak = max(peak, e)
        if peak > 0:
            mdd = max(mdd, (peak - e) / peak)
    mean = sum(rets) / len(rets) if rets else 0.0
    var = sum((r - mean) ** 2 for r in rets) / max(1, len(rets) - 1)
    std = var**0.5
    sharpe = (mean / std) * bars_per_year**0.5 if std > 0 else 0.0
    closed = [t for t in trades if t.pnl_pct is not None]
    wins = [t for t in closed if t.pnl_pct > 0]
    bh = prices[-1] / prices[0] - 1.0 if prices[0] else 0.0
    exposure = sum(positions) / n if n else 0.0
    return {
        "total_return": total,
        "buy_hold_return": bh,
        "max_drawdown": mdd,
        "sharpe": sharpe,
        "n_trades": len(closed),
        "win_rate": (len(wins) / len(closed)) if closed else None,
        "avg_trade_pct": (sum(t.pnl_pct for t in closed) / len(closed)) if closed else None,
        "exposure": exposure,
        "final_equity": equity[-1],
    }
