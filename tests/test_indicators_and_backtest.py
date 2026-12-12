"""Tests for technical indicators and strategy backtester."""

from __future__ import annotations

import math

import pytest

from stock_tracker.analytics.backtester import run_backtest
from stock_tracker.analytics.indicators import (
    calc_atr,
    calc_bollinger,
    calc_ema,
    calc_macd,
    calc_rsi,
    calc_sma,
    calc_supertrend,
    calc_vwap,
    detect_support_resistance,
)


def _sample_ohlcv(n: int = 120) -> dict[str, list]:
    closes = [1000.0 + 40.0 * math.sin(i / 6.0) + i * 0.8 for i in range(n)]
    highs = [c + 8.0 for c in closes]
    lows = [c - 8.0 for c in closes]
    opens = [closes[max(0, i - 1)] for i in range(n)]
    vols = [1_000_000 + i * 1000 for i in range(n)]
    dates = [f"2025-01-{(i % 28) + 1:02d}" for i in range(n)]
    return {"index": dates, "Open": opens, "High": highs, "Low": lows, "Close": closes, "Volume": vols}


def test_indicators_shapes_and_bounds():
    d = _sample_ohlcv()
    c, h, lo_s, v = d["Close"], d["High"], d["Low"], d["Volume"]

    sma = calc_sma(c, 20)
    ema = calc_ema(c, 20)
    rsi = calc_rsi(c, 14)
    m, s, hist = calc_macd(c)
    mid, up, lo = calc_bollinger(c, 20)
    atr = calc_atr(h, lo_s, c, 14)
    vwap = calc_vwap(h, lo_s, c, v)
    st, st_dir = calc_supertrend(h, lo_s, c)
    sr = detect_support_resistance(c)

    assert len(sma) == len(c)
    assert len(ema) == len(c)
    assert all(0.0 <= x <= 100.0 for x in rsi)
    assert len(m) == len(s) == len(hist) == len(c)
    assert all(lo[i] <= mid[i] <= up[i] for i in range(len(c)))
    assert all(x >= 0.0 for x in atr)
    assert len(vwap) == len(c)
    assert len(st) == len(c) and set(st_dir).issubset({-1, 1})
    assert "support" in sr and "resistance" in sr


@pytest.mark.parametrize("strategy", ["MA Crossover", "RSI Reversal", "MACD Signal", "Bollinger Breakout", "Supertrend"])
def test_backtester_strategies(strategy: str):
    d = _sample_ohlcv(180)
    res = run_backtest(d, strategy=strategy, capital=100_000.0, fast=5, slow=20, stop_loss_pct=5.0, take_profit_pct=15.0)
    assert len(res["equity"]) == len(d["Close"])
    assert len(res["benchmark_equity"]) == len(d["Close"])
    assert res["metrics"]["final_equity"] > 0
    assert res["metrics"]["max_drawdown_pct"] >= 0


def test_backtester_validation():
    d = _sample_ohlcv(40)
    with pytest.raises(ValueError):
        run_backtest(d, strategy="MA Crossover", fast=30, slow=10)
