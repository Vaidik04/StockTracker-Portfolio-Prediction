"""Tests for scale-invariant ML forecaster, SQLite WAL storage, and CSV/Excel import/export."""

from __future__ import annotations

import math
from pathlib import Path

from stock_tracker.data.provider import MarketDataProvider
from stock_tracker.ml.forecaster import StockForecaster, extract_features
from stock_tracker.storage.db import Database
from stock_tracker.storage.importers import export_records, import_portfolio_csv
from stock_tracker.storage.repositories import StockRepository


def test_scale_invariant_features_and_forecaster(tmp_path: Path):
    s1 = [100.0 * math.exp(0.001 * i + 0.02 * math.sin(i / 4.0)) for i in range(150)]
    s2 = [x * 50.0 for x in s1]  # 50x price scale should produce identical features

    x1, _ = extract_features(s1, include_last=True)
    x2, _ = extract_features(s2, include_last=True)
    assert len(x1) == len(x2)
    for a, b in zip(x1[-1], x2[-1]):
        assert abs(a - b) < 1e-3

    forecaster = StockForecaster(models_dir=tmp_path / "models")
    metrics = forecaster.train([s1, s2])
    assert forecaster.is_trained
    assert 0.0 <= metrics["directional_accuracy_pct"] <= 100.0

    pred = forecaster.predict(s1, horizon=7)
    assert len(pred["median"]) == 7
    assert all(pred["lower"][i] <= pred["median"][i] <= pred["upper"][i] for i in range(7))


def test_storage_and_csv_import_export(tmp_path: Path):
    db = Database(tmp_path / "test.db")
    repo = StockRepository(db)

    csv_text = (
        "Symbol,Exchange,Shares,Purchase Price,Purchase Date\n"
        "TATASTEEL,NSE,5.0,144.55,2025-05-06\n"
        "IOC,BSE,5.0,145.3,2025-05-06\n"
    )
    res = import_portfolio_csv(repo, csv_text)
    assert res == {"imported": 2, "skipped": 0}

    txs = repo.list_transactions()
    assert txs[0]["symbol"] == "TATASTEEL.NS"
    assert txs[1]["symbol"] == "IOC.BO"

    for fmt in ("csv", "json", "xlsx"):
        raw, _mime, ext = export_records(txs, fmt)
        assert ext == fmt
        assert len(raw) > 10

    # TTL quote cache test in offline mode
    provider = MarketDataProvider(repo=repo, offline_mode=True)
    q1 = provider.get_batch_quotes(["RELIANCE.NS"])
    q2 = provider.get_batch_quotes(["RELIANCE.NS"])
    assert q1["RELIANCE.NS"]["price"] == q2["RELIANCE.NS"]["price"]

    db.close()
