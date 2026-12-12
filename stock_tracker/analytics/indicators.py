"""Vectorized technical indicators and support/resistance detection."""

from __future__ import annotations

import numpy as np
import pandas as pd


def calc_sma(closes: list[float], period: int) -> list[float | None]:
    s = pd.Series(closes, dtype=float)
    res = s.rolling(window=period, min_periods=1).mean()
    return [None if pd.isna(v) else round(float(v), 2) for v in res]


def calc_ema(closes: list[float], period: int) -> list[float]:
    s = pd.Series(closes, dtype=float)
    res = s.ewm(span=period, adjust=False).mean()
    return [round(float(v), 2) for v in res]


def calc_rsi(closes: list[float], period: int = 14) -> list[float]:
    if len(closes) < 2:
        return [50.0] * len(closes)
    s = pd.Series(closes, dtype=float)
    delta = s.diff()
    gain = delta.clip(lower=0.0)
    loss = (-delta).clip(lower=0.0)
    avg_gain = gain.ewm(alpha=1.0 / period, adjust=False).mean()
    avg_loss = loss.ewm(alpha=1.0 / period, adjust=False).mean()
    rs = avg_gain / avg_loss.replace(0.0, np.nan)
    rsi = 100.0 - (100.0 / (1.0 + rs))
    rsi = rsi.fillna(100.0)
    # Neutralize first bar
    rsi.iloc[0] = 50.0
    return [round(float(v), 2) for v in rsi]


def calc_macd(
    closes: list[float], fast: int = 12, slow: int = 26, signal: int = 9
) -> tuple[list[float], list[float], list[float]]:
    s = pd.Series(closes, dtype=float)
    ema_f = s.ewm(span=fast, adjust=False).mean()
    ema_s = s.ewm(span=slow, adjust=False).mean()
    macd_line = ema_f - ema_s
    sig_line = macd_line.ewm(span=signal, adjust=False).mean()
    hist = macd_line - sig_line
    return (
        [round(float(v), 3) for v in macd_line],
        [round(float(v), 3) for v in sig_line],
        [round(float(v), 3) for v in hist],
    )


def calc_bollinger(
    closes: list[float], period: int = 20, std_mult: float = 2.0
) -> tuple[list[float], list[float], list[float]]:
    s = pd.Series(closes, dtype=float)
    mid = s.rolling(window=period, min_periods=1).mean()
    std = s.rolling(window=period, min_periods=1).std(ddof=0).fillna(0.0)
    up = mid + std_mult * std
    lo = mid - std_mult * std
    return (
        [round(float(v), 2) for v in mid],
        [round(float(v), 2) for v in up],
        [round(float(v), 2) for v in lo],
    )


def calc_atr(highs: list[float], lows: list[float], closes: list[float], period: int = 14) -> list[float]:
    h = pd.Series(highs, dtype=float)
    lo = pd.Series(lows, dtype=float)
    c = pd.Series(closes, dtype=float)
    prev_c = c.shift(1).fillna(c.iloc[0] if len(c) else 0.0)
    tr = pd.concat([(h - lo).abs(), (h - prev_c).abs(), (lo - prev_c).abs()], axis=1).max(axis=1)
    atr = tr.ewm(alpha=1.0 / period, adjust=False).mean()
    return [round(float(v), 2) for v in atr]


def calc_vwap(highs: list[float], lows: list[float], closes: list[float], volumes: list[int]) -> list[float]:
    tp = (pd.Series(highs, dtype=float) + pd.Series(lows, dtype=float) + pd.Series(closes, dtype=float)) / 3.0
    vol = pd.Series(volumes, dtype=float).replace(0.0, np.nan)
    cum_vp = (tp * vol.fillna(0.0)).cumsum()
    cum_v = vol.fillna(0.0).cumsum().replace(0.0, np.nan)
    vwap = (cum_vp / cum_v).fillna(tp)
    return [round(float(v), 2) for v in vwap]


def calc_supertrend(
    highs: list[float], lows: list[float], closes: list[float], period: int = 10, multiplier: float = 3.0
) -> tuple[list[float], list[int]]:
    """Return (supertrend_values, direction) where direction is 1 (bullish) or -1 (bearish)."""
    n = len(closes)
    if n == 0:
        return [], []
    atr = calc_atr(highs, lows, closes, period)
    hl2 = [(highs[i] + lows[i]) / 2.0 for i in range(n)]
    upper = [hl2[i] + multiplier * atr[i] for i in range(n)]
    lower = [hl2[i] - multiplier * atr[i] for i in range(n)]

    st = [0.0] * n
    direction = [1] * n
    st[0] = lower[0]

    for i in range(1, n):
        if upper[i] < upper[i - 1] or closes[i - 1] > upper[i - 1]:
            final_up = upper[i]
        else:
            final_up = upper[i - 1]
        upper[i] = final_up

        if lower[i] > lower[i - 1] or closes[i - 1] < lower[i - 1]:
            final_lo = lower[i]
        else:
            final_lo = lower[i - 1]
        lower[i] = final_lo

        if direction[i - 1] == 1:
            if closes[i] < lower[i]:
                direction[i] = -1
                st[i] = upper[i]
            else:
                direction[i] = 1
                st[i] = lower[i]
        else:
            if closes[i] > upper[i]:
                direction[i] = 1
                st[i] = lower[i]
            else:
                direction[i] = -1
                st[i] = upper[i]

    return [round(v, 2) for v in st], direction


def detect_support_resistance(closes: list[float], window: int = 10) -> dict[str, list[float]]:
    """Detect local pivot support and resistance levels."""
    if len(closes) < window * 2 + 1:
        return {"support": [], "resistance": []}
    supports: list[float] = []
    resistances: list[float] = []
    for i in range(window, len(closes) - window):
        seg = closes[i - window : i + window + 1]
        if closes[i] == min(seg):
            supports.append(round(closes[i], 2))
        if closes[i] == max(seg):
            resistances.append(round(closes[i], 2))
    return {
        "support": sorted(set(supports))[-3:],
        "resistance": sorted(set(resistances))[-3:],
    }
