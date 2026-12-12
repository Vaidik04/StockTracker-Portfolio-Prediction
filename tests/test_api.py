"""End-to-end FastAPI TestClient integration tests."""

from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient

from stock_tracker.ui.api import create_app


def test_full_api_lifecycle(tmp_path: Path):
    app = create_app(
        db_path=tmp_path / "api_test.db",
        offline_mode=True,
        models_dir=tmp_path / "models",
    )
    client = TestClient(app)

    assert client.get("/").status_code == 200
    assert client.get("/api/health").json()["data_source"] == "DEMO"
    assert len(client.get("/api/symbols/search?q=reliance").json()) >= 1

    # Add portfolio transactions
    r = client.post(
        "/api/portfolio/tx",
        json={"symbol": "RELIANCE", "type": "BUY", "quantity": 10, "price": 2500.0},
    )
    assert r.status_code == 200
    r2 = client.post(
        "/api/portfolio/tx",
        json={"symbol": "TCS", "type": "BUY", "quantity": 5, "price": 3400.0},
    )
    assert r2.status_code == 200

    # Watchlist & Alerts
    assert client.post("/api/watchlist", json={"symbol": "INFY"}).json()["symbol"] == "INFY.NS"
    wl_syms = [w["symbol"] for w in client.get("/api/watchlist").json()]
    assert "INFY.NS" in wl_syms
    al = client.post("/api/alerts", json={"symbol": "RELIANCE", "condition": "Above", "target_price": 100.0})
    assert al.status_code == 200

    # Dashboard (also evaluates alerts)
    dash = client.get("/api/dashboard").json()
    assert len(dash["indices"]) >= 4
    assert len(dash["triggered_alerts"]) >= 1

    # Technical Analysis, Backtest, Risk, Screener, News, ML
    an = client.get("/api/analysis/RELIANCE.NS?period=6mo").json()
    assert len(an["ohlcv"]["Close"]) > 30

    bt = client.post("/api/backtest", json={"symbol": "RELIANCE.NS", "strategy": "Supertrend"}).json()
    assert "sharpe" in bt["metrics"]

    risk = client.get("/api/risk").json()
    assert "beta" in risk["metrics"]

    assert len(client.get("/api/screener").json()) >= 1
    assert len(client.get("/api/news").json()) >= 1

    assert client.post("/api/ml/train").status_code == 200
    pred = client.get("/api/ml/predict/RELIANCE.NS?horizon=7").json()
    assert len(pred["median"]) == 7

    # Export CSV & Excel
    assert client.get("/api/export/portfolio/csv").status_code == 200
    assert client.get("/api/export/portfolio/xlsx").status_code == 200

    # Strict validation & 404 checks
    assert client.get("/api/analysis/RELIANCE.NS?period=invalid").status_code == 400
    assert client.delete("/api/alerts/nonexistent-id").status_code == 404
    assert client.delete("/api/watchlist/UNKNOWN_SYM").status_code == 404
    assert client.post("/api/alerts", json={"symbol": "TCS", "condition": "InvalidCond", "target_price": 100}).status_code == 422

    app.state.db.close()
