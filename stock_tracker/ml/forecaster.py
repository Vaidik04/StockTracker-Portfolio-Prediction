"""Scale-invariant ML forecaster with TimeSeriesSplit walk-forward CV and quantile prediction cones."""

from __future__ import annotations

import math
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import GradientBoostingRegressor
from sklearn.metrics import mean_absolute_error, root_mean_squared_error
from sklearn.model_selection import TimeSeriesSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from stock_tracker.analytics.indicators import calc_bollinger, calc_macd, calc_rsi, calc_sma
from stock_tracker.config import MODELS_DIR

FEATURE_NAMES = [
    "sma5_ratio",
    "sma20_ratio",
    "sma50_ratio",
    "bb_upper_dist",
    "bb_lower_dist",
    "rsi_norm",
    "macd_norm",
    "ret_1d",
    "ret_5d",
    "ret_20d",
    "vol_10d",
]


def extract_features(closes: list[float], include_last: bool = False) -> tuple[list[list[float]], list[float]]:
    """Build strictly scale-invariant technical features (no raw price leakage)."""
    if len(closes) < 60:
        return [], []

    rsi = calc_rsi(closes)
    macd_l, _, _ = calc_macd(closes)
    sma5 = calc_sma(closes, 5)
    sma20 = calc_sma(closes, 20)
    sma50 = calc_sma(closes, 50)
    _mid, bb_up, bb_lo = calc_bollinger(closes, 20)

    end_idx = len(closes) if include_last else len(closes) - 1
    X: list[list[float]] = []
    y: list[float] = []

    for i in range(50, end_idx):
        c = closes[i] or 1.0
        s5 = sma5[i] or c
        s20 = sma20[i] or c
        s50 = sma50[i] or c
        vol10 = sum(
            abs(closes[j] - closes[j - 1]) / (closes[j - 1] or 1.0)
            for j in range(i - 9, i + 1)
        ) / 10.0

        feat = [
            s5 / c - 1.0,
            s20 / c - 1.0,
            s50 / c - 1.0,
            (bb_up[i] - c) / c,
            (c - bb_lo[i]) / c,
            rsi[i] / 100.0,
            macd_l[i] / c,
            (c - closes[i - 1]) / (closes[i - 1] or 1.0),
            (c - closes[i - 5]) / (closes[i - 5] or 1.0),
            (c - closes[i - 20]) / (closes[i - 20] or 1.0),
            vol10,
        ]
        X.append(feat)
        if i < len(closes) - 1:
            y.append(math.log((closes[i + 1] or c) / c))
    return X, y


class StockForecaster:
    """Trains quantile GBR models (10th / 50th / 90th pct) with TimeSeriesSplit walk-forward CV."""

    def __init__(self, models_dir: Path = MODELS_DIR) -> None:
        self.models_dir = Path(models_dir)
        self.model_path = self.models_dir / "forecaster_v3.joblib"
        self.models: dict[str, Pipeline] = {}
        self.metrics: dict[str, Any] = {}
        self._load_if_exists()

    def _load_if_exists(self) -> None:
        if self.model_path.exists():
            try:
                bundle = joblib.load(self.model_path)
                self.models = bundle["models"]
                self.metrics = bundle["metrics"]
            except Exception:
                self.models = {}
                self.metrics = {}

    @property
    def is_trained(self) -> bool:
        return "q50" in self.models

    def train(self, series_list: list[list[float]]) -> dict[str, Any]:
        """Train quantile models on multiple stock histories using TimeSeriesSplit evaluation."""
        all_X: list[list[float]] = []
        all_y: list[float] = []
        for closes in series_list:
            X, y = extract_features(closes, include_last=False)
            if X and y:
                all_X.extend(X)
                all_y.extend(y)

        if len(all_X) < 120:
            raise ValueError("Insufficient historical bars to train ML model")

        X_arr = np.array(all_X, dtype=float)
        y_arr = np.array(all_y, dtype=float)

        # Walk-forward TimeSeriesSplit evaluation
        tscv = TimeSeriesSplit(n_splits=3)
        dir_accs: list[float] = []
        rmses: list[float] = []
        maes: list[float] = []

        for train_idx, test_idx in tscv.split(X_arr):
            pipe = Pipeline([
                ("scaler", StandardScaler()),
                ("gbr", GradientBoostingRegressor(
                    loss="squared_error", n_estimators=100, max_depth=3, learning_rate=0.05, random_state=42
                )),
            ])
            pipe.fit(X_arr[train_idx], y_arr[train_idx])
            preds = pipe.predict(X_arr[test_idx])
            y_te = y_arr[test_idx]
            dir_acc = float(np.mean(np.sign(preds) == np.sign(y_te)) * 100.0)
            dir_accs.append(dir_acc)
            rmses.append(float(root_mean_squared_error(y_te, preds)))
            maes.append(float(mean_absolute_error(y_te, preds)))

        # Fit final quantile models on full dataset
        self.models = {}
        for key, alpha in [("q10", 0.10), ("q50", 0.50), ("q90", 0.90)]:
            pipe = Pipeline([
                ("scaler", StandardScaler()),
                ("gbr", GradientBoostingRegressor(
                    loss="quantile",
                    alpha=alpha,
                    n_estimators=120,
                    max_depth=3,
                    learning_rate=0.05,
                    random_state=42,
                )),
            ])
            pipe.fit(X_arr, y_arr)
            self.models[key] = pipe

        importances = self.models["q50"].named_steps["gbr"].feature_importances_.tolist()
        top_features = sorted(
            [{"name": n, "importance": round(float(imp), 4)} for n, imp in zip(FEATURE_NAMES, importances)],
            key=lambda d: d["importance"],
            reverse=True,
        )

        self.metrics = {
            "samples": len(all_X),
            "directional_accuracy_pct": round(float(np.mean(dir_accs)), 1),
            "cv_rmse": round(float(np.mean(rmses)), 5),
            "cv_mae": round(float(np.mean(maes)), 5),
            "top_features": top_features[:6],
        }

        self.models_dir.mkdir(parents=True, exist_ok=True)
        joblib.dump({"models": self.models, "metrics": self.metrics}, self.model_path)
        return self.metrics

    def predict(self, closes: list[float], horizon: int = 7) -> dict[str, Any]:
        """Forecast multi-day median, lower (10%), and upper (90%) price trajectories."""
        if len(closes) < 60:
            raise ValueError("Need at least 60 daily closes for forecasting")

        cur = float(closes[-1])
        rets = [math.log(closes[i] / closes[i - 1]) for i in range(1, len(closes)) if closes[i - 1] > 0]
        hist_vol = float(np.std(rets, ddof=1)) if len(rets) > 1 else 0.015

        median_path: list[float] = []
        lower_path: list[float] = []
        upper_path: list[float] = []

        if self.is_trained:
            sim_closes = list(closes)
            cur_lo = cur
            cur_hi = cur
            for step in range(horizon):
                X_step, _ = extract_features(sim_closes, include_last=True)
                feat = [X_step[-1]]
                r_med = float(np.clip(self.models["q50"].predict(feat)[0], -0.06, 0.06))
                r_lo = float(np.clip(self.models["q10"].predict(feat)[0], -0.09, 0.04))
                r_hi = float(np.clip(self.models["q90"].predict(feat)[0], -0.04, 0.09))

                next_med = sim_closes[-1] * math.exp(r_med)
                # Ensure ordered quantile cone
                cur_lo = min(next_med * 0.99, cur_lo * math.exp(min(r_lo, r_med)))
                cur_hi = max(next_med * 1.01, cur_hi * math.exp(max(r_hi, r_med)))

                median_path.append(round(next_med, 2))
                lower_path.append(round(cur_lo, 2))
                upper_path.append(round(cur_hi, 2))
                sim_closes.append(next_med)
        else:
            mu = float(np.mean(rets)) if rets else 0.0003
            p = cur
            for i in range(1, horizon + 1):
                p = p * math.exp(mu)
                band = p * hist_vol * math.sqrt(i) * 1.645
                median_path.append(round(p, 2))
                lower_path.append(round(max(1.0, p - band), 2))
                upper_path.append(round(p + band, 2))

        target = median_path[-1]
        exp_chg_pct = (target - cur) / cur * 100.0 if cur else 0.0
        trend = "Bullish" if target >= cur else "Bearish"

        return {
            "current_price": round(cur, 2),
            "predicted_price": target,
            "expected_change_pct": round(exp_chg_pct, 2),
            "trend": trend,
            "daily_volatility_pct": round(hist_vol * 100.0, 2),
            "model_trained": self.is_trained,
            "model_metrics": self.metrics,
            "history": [round(float(x), 2) for x in closes[-60:]],
            "median": median_path,
            "lower": lower_path,
            "upper": upper_path,
        }
