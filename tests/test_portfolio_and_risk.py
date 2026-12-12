"""Tests for FIFO portfolio accounting, XIRR, tax estimation, and covariance risk engine."""

from __future__ import annotations

from datetime import datetime

from stock_tracker.analytics.portfolio_math import compute_portfolio_curve, compute_xirr, summarize_portfolio
from stock_tracker.analytics.risk import analyze_portfolio_risk


def test_fifo_lots_tax_and_xirr():
    txs = [
        {"symbol": "RELIANCE.NS", "type": "BUY", "quantity": 10, "price": 2000.0, "fees": 50.0, "date": "2023-01-10"},
        {"symbol": "RELIANCE.NS", "type": "BUY", "quantity": 10, "price": 2500.0, "fees": 50.0, "date": "2025-01-10"},
        {"symbol": "RELIANCE.NS", "type": "SELL", "quantity": 12, "price": 2800.0, "fees": 60.0, "date": "2025-06-10"},
        {"symbol": "RELIANCE.NS", "type": "DIVIDEND", "quantity": 8, "price": 10.0, "fees": 0.0, "date": "2025-07-01"},
    ]
    quotes = {"RELIANCE.NS": {"price": 3000.0, "change": 30.0}}
    res = summarize_portfolio(txs, quotes)

    assert len(res["holdings"]) == 1
    h = res["holdings"][0]
    assert h["shares"] == 8.0
    assert abs(h["avg_buy"] - 2505.0) < 0.01  # Remaining 8 shares from 2nd lot (2500 + 50/10)
    assert h["dividends"] == 80.0
    assert res["summary"]["ltcg_realized"] > 0
    assert res["summary"]["stcg_realized"] > 0
    assert res["summary"]["xirr"] is not None


def test_xirr_known_return():
    cfs = [
        (datetime(2024, 1, 1), -10000.0),
        (datetime(2025, 1, 1), 11500.0),
    ]
    xirr = compute_xirr(cfs)
    assert xirr is not None
    assert 14.5 <= xirr <= 15.5


def test_risk_engine_and_portfolio_curve():
    dates = [f"2025-01-{i:02d}" for i in range(1, 21)]
    ohlcv_map = {
        "RELIANCE.NS": {"index": dates, "Close": [2500 + i * 10 for i in range(20)]},
        "TCS.NS": {"index": dates, "Close": [3400 + ((-1) ** i) * 20 + i * 5 for i in range(20)]},
    }
    bench = {"index": dates, "Close": [23000 + i * 40 for i in range(20)]}
    holdings = [
        {"symbol": "RELIANCE.NS", "sector": "Oil & Gas", "shares": 10, "current_value": 26900.0},
        {"symbol": "TCS.NS", "sector": "IT Services", "shares": 5, "current_value": 17475.0},
    ]

    curve = compute_portfolio_curve(holdings, ohlcv_map, bench)
    assert len(curve["dates"]) == 20
    assert curve["portfolio_norm"][0] == 100.0
    assert curve["benchmark_norm"][0] == 100.0

    risk = analyze_portfolio_risk(holdings, ohlcv_map, bench)
    assert risk["correlation"]["symbols"] == ["RELIANCE.NS", "TCS.NS"]
    assert risk["metrics"]["var_95"] >= 0
    assert risk["metrics"]["cvar_95"] >= risk["metrics"]["var_95"]
    assert sum(risk["sector_exposure"].values()) == 100.0


def test_split_corporate_action():
    txs = [
        {"symbol": "TATAMOTORS.NS", "type": "BUY", "quantity": 10, "price": 1000.0, "fees": 0.0, "date": "2024-01-01"},
        {"symbol": "TATAMOTORS.NS", "type": "SPLIT", "quantity": 2, "price": 0.0, "fees": 0.0, "date": "2024-06-01"},
    ]
    res = summarize_portfolio(txs, {"TATAMOTORS.NS": {"price": 520.0, "change": 5.0}})
    h = res["holdings"][0]
    assert h["shares"] == 20.0
    assert abs(h["avg_buy"] - 500.0) < 0.01
    assert abs(h["invested"] - 10000.0) < 0.01
