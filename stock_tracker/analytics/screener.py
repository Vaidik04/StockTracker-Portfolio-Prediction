"""Multi-factor NSE stock screener backed by live/cached OHLCV and technical signals."""

from __future__ import annotations

from typing import Any

from stock_tracker.analytics.indicators import calc_rsi, calc_sma
from stock_tracker.config import NIFTY50_STOCKS
from stock_tracker.data.provider import MarketDataProvider


def run_screener(
    provider: MarketDataProvider,
    sector: str = "All",
    direction: str = "All",
    min_price: float = 0.0,
    max_price: float = 1e9,
    min_rsi: float = 0.0,
    max_rsi: float = 100.0,
    universe_limit: int = 30,
) -> list[dict[str, Any]]:
    """Screen top NSE stocks by price, sector, daily move, RSI, and SMA20/50 trend."""
    candidates = [
        (sym, name, sec, px)
        for sym, name, sec, px in NIFTY50_STOCKS[:universe_limit]
        if sector == "All" or sec.lower() == sector.lower()
    ]
    quotes = provider.get_batch_quotes([c[0] for c in candidates])

    rows: list[dict[str, Any]] = []
    for sym, name, sec, _px in candidates:
        q = quotes.get(sym, {})
        price = float(q.get("price") or 0.0)
        chg_pct = float(q.get("change_pct") or 0.0)
        vol = int(q.get("volume") or 0)

        if price < min_price or price > max_price:
            continue
        if direction == "Gainers" and chg_pct < 0:
            continue
        if direction == "Losers" and chg_pct > 0:
            continue

        ohlcv = provider.get_ohlcv(sym, period="3mo")
        closes = ohlcv.get("Close", [])
        rsi = calc_rsi(closes)[-1] if closes else 50.0
        if rsi < min_rsi or rsi > max_rsi:
            continue

        sma20 = calc_sma(closes, 20)[-1] if closes else price
        sma50 = calc_sma(closes, 50)[-1] if closes else price
        signal = "Bullish" if (sma20 and sma50 and price > sma20 > sma50) else (
            "Bearish" if (sma20 and sma50 and price < sma20 < sma50) else "Neutral"
        )
        h52 = max(ohlcv.get("High", [price]))
        l52 = min(ohlcv.get("Low", [price]))

        rows.append(
            {
                "symbol": sym,
                "name": name,
                "sector": sec,
                "price": round(price, 2),
                "change_pct": round(chg_pct, 2),
                "volume": vol,
                "rsi": round(rsi, 1),
                "signal": signal,
                "period_high": round(float(h52), 2),
                "period_low": round(float(l52), 2),
                "source": q.get("source", "DEMO"),
            }
        )

    rows.sort(key=lambda r: abs(r["change_pct"]), reverse=True)
    return rows
