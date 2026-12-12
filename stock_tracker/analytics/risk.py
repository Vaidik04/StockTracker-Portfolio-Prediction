"""Institutional portfolio risk engine: Covariance Beta, Alpha, Sharpe, Sortino, VaR, CVaR, Correlation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd


def analyze_portfolio_risk(
    holdings: list[dict[str, Any]],
    ohlcv_by_sym: dict[str, dict[str, Any]],
    benchmark_ohlcv: dict[str, Any] | None = None,
    risk_free_annual: float = 0.065,
) -> dict[str, Any]:
    """Compute portfolio risk metrics and pairwise correlation matrix on aligned trading dates."""
    if not holdings:
        raise ValueError("Portfolio is empty")

    series_map: dict[str, pd.Series] = {}
    weights_raw: dict[str, float] = {}
    sector_exposure: dict[str, float] = {}

    for h in holdings:
        sym = h["symbol"]
        d = ohlcv_by_sym.get(sym)
        if not d or len(d.get("Close", [])) < 5:
            continue
        s = pd.Series(d["Close"], index=pd.to_datetime(d["index"]), dtype=float).pct_change().dropna()
        if not s.empty:
            series_map[sym] = s
            val = float(h["current_value"])
            weights_raw[sym] = val
            sec = h.get("sector", "Equity")
            sector_exposure[sec] = sector_exposure.get(sec, 0.0) + val

    if not series_map:
        raise ValueError("Insufficient historical price data for holdings")

    df_rets = pd.DataFrame(series_map).dropna()
    if df_rets.empty or len(df_rets) < 3:
        raise ValueError("Not enough overlapping trading days across holdings")

    total_val = sum(weights_raw.values()) or 1.0
    weights = np.array([weights_raw[col] / total_val for col in df_rets.columns], dtype=float)
    port_rets = (df_rets.values @ weights)

    mu_d = float(np.mean(port_rets))
    sig_d = float(np.std(port_rets, ddof=1)) if len(port_rets) > 1 else 0.0
    ann_vol = sig_d * np.sqrt(252.0)
    ann_ret = mu_d * 252.0

    rf_d = risk_free_annual / 252.0
    sharpe = ((mu_d - rf_d) / sig_d * np.sqrt(252.0)) if sig_d > 1e-12 else 0.0

    downside = port_rets[port_rets < rf_d] - rf_d
    down_sig = float(np.sqrt(np.mean(downside ** 2))) if len(downside) > 0 else 0.0
    sortino = ((mu_d - rf_d) / down_sig * np.sqrt(252.0)) if down_sig > 1e-12 else 0.0

    # Equity curve & drawdown
    eq = np.cumprod(1.0 + port_rets)
    peaks = np.maximum.accumulate(eq)
    drawdowns = (peaks - eq) / peaks * 100.0
    max_dd = float(np.max(drawdowns)) if len(drawdowns) else 0.0
    calmar = (ann_ret * 100.0 / max_dd) if max_dd > 1e-9 else 0.0

    # Historical VaR & CVaR (95%)
    q5 = float(np.percentile(port_rets, 5))
    var_95_amt = max(0.0, -q5 * total_val)
    tail = port_rets[port_rets <= q5]
    cvar_95_amt = max(0.0, -float(np.mean(tail)) * total_val) if len(tail) else var_95_amt

    # Covariance Beta & Alpha vs Benchmark (Nifty 50)
    beta = 1.0
    alpha_pct = 0.0
    if benchmark_ohlcv and len(benchmark_ohlcv.get("Close", [])) >= 5:
        b_ser = pd.Series(
            benchmark_ohlcv["Close"],
            index=pd.to_datetime(benchmark_ohlcv["index"]),
            dtype=float,
        ).pct_change().dropna()
        aligned = pd.concat(
            [pd.Series(port_rets, index=df_rets.index, name="p"), b_ser.rename("m")], axis=1
        ).dropna()
        if len(aligned) >= 5 and float(aligned["m"].var(ddof=1)) > 1e-12:
            cov_pm = float(aligned["p"].cov(aligned["m"]))
            var_m = float(aligned["m"].var(ddof=1))
            beta = cov_pm / var_m
            mkt_ann = float(aligned["m"].mean()) * 252.0
            alpha_pct = (ann_ret - (risk_free_annual + beta * (mkt_ann - risk_free_annual))) * 100.0

    # Pairwise correlation matrix
    corr_df = df_rets.corr().fillna(1.0).round(2)
    symbols = list(corr_df.columns)
    off_diag = [
        float(corr_df.iloc[i, j])
        for i in range(len(symbols))
        for j in range(i + 1, len(symbols))
    ]
    avg_corr = float(np.mean(off_diag)) if off_diag else 1.0

    sector_pct = {
        sec: round(val / total_val * 100.0, 1)
        for sec, val in sorted(sector_exposure.items(), key=lambda x: x[1], reverse=True)
    }

    return {
        "metrics": {
            "total_value": round(total_val, 2),
            "annual_return_pct": round(ann_ret * 100.0, 2),
            "annual_volatility_pct": round(ann_vol * 100.0, 2),
            "beta": round(beta, 2),
            "alpha_pct": round(alpha_pct, 2),
            "sharpe": round(sharpe, 2),
            "sortino": round(sortino, 2),
            "calmar": round(calmar, 2),
            "max_drawdown_pct": round(max_dd, 2),
            "var_95": round(var_95_amt, 2),
            "cvar_95": round(cvar_95_amt, 2),
            "avg_correlation": round(avg_corr, 2),
        },
        "correlation": {
            "symbols": symbols,
            "matrix": corr_df.values.tolist(),
        },
        "sector_exposure": sector_pct,
        "drawdown_series": {
            "dates": [d.strftime("%Y-%m-%d") for d in df_rets.index],
            "equity": [round(float(x * total_val), 2) for x in eq],
            "drawdown_pct": [round(float(-x), 2) for x in drawdowns],
        },
    }
