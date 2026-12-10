"""Signal generators.

Every generator returns a position per bar: 1 = long, 0 = flat.
The position for bar i is computed from data up to and including bar i;
the engine executes it at the NEXT bar's close (one-bar delay, no lookahead).
"""
from __future__ import annotations


def buy_hold(n: int) -> list[int]:
    return [1] * n


def momentum(prices: list[float], lookback: int = 20, entry_th: float = 0.10, exit_th: float = 0.0) -> list[int]:
    """Long when lookback-bar return exceeds entry_th; exit when it drops below exit_th."""
    n = len(prices)
    pos = [0] * n
    holding = False
    for i in range(lookback, n):
        ret = prices[i] / prices[i - lookback] - 1.0
        if not holding and ret > entry_th:
            holding = True
        elif holding and ret < exit_th:
            holding = False
        pos[i] = 1 if holding else 0
    return pos


def mean_reversion(prices: list[float], sma_len: int = 30, band: float = 0.15, max_hold: int = 10) -> list[int]:
    """Long when price dips band*100% below its SMA; exit at the SMA or after max_hold bars."""
    n = len(prices)
    pos = [0] * n
    holding = False
    held = 0
    for i in range(n):
        if i >= sma_len - 1:
            sma = sum(prices[i - sma_len + 1 : i + 1]) / sma_len
            if not holding and prices[i] < sma * (1.0 - band):
                holding = True
                held = 0
            elif holding:
                held += 1
                if prices[i] >= sma or held >= max_hold:
                    holding = False
        pos[i] = 1 if holding else 0
    return pos


def build(name: str, prices: list[float], **kw) -> list[int]:
    if name == "hold":
        return buy_hold(len(prices))
    if name == "momentum":
        return momentum(prices, lookback=kw.get("lookback", 20), entry_th=kw.get("entry_th", 0.10), exit_th=kw.get("exit_th", 0.0))
    if name == "meanrev":
        return mean_reversion(prices, sma_len=kw.get("sma", 30), band=kw.get("band", 0.15), max_hold=kw.get("max_hold", 10))
    raise ValueError(f"unknown strategy: {name}")
