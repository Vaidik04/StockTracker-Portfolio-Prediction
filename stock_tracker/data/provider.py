"""Batched market data provider with SQLite OHLCV/fundamentals caching and Live/Cached/Demo tracking."""

from __future__ import annotations

import math
import random
import threading
import time
from datetime import datetime, timedelta
from typing import Any

import yfinance as yf

from stock_tracker.config import get_base_price, get_symbol_meta, is_indian_market_open, normalize_symbol
from stock_tracker.logging_config import get_logger
from stock_tracker.storage.repositories import StockRepository

logger = get_logger(__name__)
VALID_PERIODS = {"1d", "2d", "5d", "1mo", "3mo", "6mo", "1y", "2y", "3y", "5y", "ytd", "max"}


class MarketDataProvider:
    """Fetches real market data via batched yfinance with SQLite cache and deterministic demo fallback."""

    def __init__(self, repo: StockRepository | None = None, offline_mode: bool = False) -> None:
        self.repo = repo
        self.offline_mode = offline_mode
        self._lock = threading.Lock()
        self.last_quotes: dict[str, dict[str, Any]] = {}
        self._quote_ts: dict[str, float] = {}
        self.data_source: str = "DEMO" if offline_mode else "LIVE"

    def _period_days(self, period: str) -> int:
        return {
            "1d": 2,
            "2d": 5,
            "5d": 7,
            "1mo": 30,
            "3mo": 90,
            "6mo": 180,
            "1y": 252,
            "2y": 504,
            "3y": 756,
            "5y": 1260,
            "ytd": 200,
            "max": 1260,
        }.get(period, 252)

    def _generate_fallback_ohlcv(self, symbol: str, period: str) -> dict[str, list[Any]]:
        sym = normalize_symbol(symbol)
        base = get_base_price(sym)
        n = self._period_days(period)
        vol = 0.008 if sym.startswith("^") else 0.015

        # Deterministic seed per symbol+day so repeated calls don't jump wildly,
        # while short 2d live ticks can nudge smoothly from last quote.
        rng = random.Random(f"{sym}_{period}_{datetime.now().strftime('%Y-%m-%d')}")
        if period in ("1d", "2d") and sym in self.last_quotes:
            prev_p = float(self.last_quotes[sym]["price"])
            closes = [prev_p]
            for _ in range(n - 1):
                closes.append(max(1.0, closes[-1] * (1.0 + random.gauss(0.0001, vol * 0.25))))
        else:
            closes = [base]
            for _ in range(n - 1):
                ret = rng.gauss(0.0003, vol)
                closes.append(max(1.0, closes[-1] * math.exp(ret)))

        highs = [round(c * (1.0 + rng.uniform(0.002, 0.010)), 2) for c in closes]
        lows = [round(c * (1.0 - rng.uniform(0.002, 0.010)), 2) for c in closes]
        opens = [round(closes[i - 1] if i > 0 else closes[0], 2) for i in range(n)]
        closes = [round(c, 2) for c in closes]
        vols = [
            int(rng.randint(80_000, 600_000) if c > 5000 else rng.randint(500_000, 12_000_000))
            for c in closes
        ]
        today = datetime.now().date()
        dates = [(today - timedelta(days=n - 1 - i)).strftime("%Y-%m-%d") for i in range(n)]
        return {
            "index": dates,
            "Open": opens,
            "High": highs,
            "Low": lows,
            "Close": closes,
            "Volume": vols,
            "source": "DEMO",
        }

    def get_ohlcv(self, symbol: str, period: str = "6mo", force_refresh: bool = False) -> dict[str, Any]:
        """Return OHLCV dict with keys: index, Open, High, Low, Close, Volume, source."""
        sym = normalize_symbol(symbol)
        if not sym:
            raise ValueError("Symbol cannot be empty")
        if period not in VALID_PERIODS:
            raise ValueError(f"Unsupported period: {period}")

        cache_ttl = 5 if is_indian_market_open() else 60
        if self.repo and not force_refresh:
            cached = self.repo.load_ohlcv(sym, period, max_age_minutes=cache_ttl)
            if cached and cached.get("Close"):
                cached["source"] = "CACHED"
                return cached

        if not self.offline_mode:
            try:
                hist = yf.Ticker(sym).history(period=period, auto_adjust=True)
                if hist is not None and not hist.empty:
                    data = {
                        "index": [str(d.date()) for d in hist.index],
                        "Open": [round(float(x), 2) for x in hist["Open"].tolist()],
                        "High": [round(float(x), 2) for x in hist["High"].tolist()],
                        "Low": [round(float(x), 2) for x in hist["Low"].tolist()],
                        "Close": [round(float(x), 2) for x in hist["Close"].tolist()],
                        "Volume": [int(x) for x in hist["Volume"].fillna(0).tolist()],
                        "source": "LIVE",
                    }
                    if self.repo:
                        self.repo.save_ohlcv(sym, period, data)
                    self.data_source = "LIVE"
                    return data
            except Exception as exc:
                logger.warning("yfinance OHLCV fetch failed for %s (%s): %s", sym, period, exc)

        self.data_source = "DEMO"
        return self._generate_fallback_ohlcv(sym, period)

    def get_batch_quotes(self, symbols: list[str], force_refresh: bool = False) -> dict[str, dict[str, Any]]:
        """Fetch latest price/change/volume for a list of symbols with TTL cache + batched yf.download."""
        norm_syms = sorted({normalize_symbol(s) for s in symbols if normalize_symbol(s)})
        if not norm_syms:
            return {}

        ttl = 15.0 if is_indian_market_open() else 180.0
        now_mono = time.monotonic()
        quotes: dict[str, dict[str, Any]] = {}
        missing_syms: list[str] = []

        with self._lock:
            for sym in norm_syms:
                ts = self._quote_ts.get(sym, 0.0)
                if not force_refresh and sym in self.last_quotes and (now_mono - ts) < ttl:
                    quotes[sym] = self.last_quotes[sym]
                else:
                    missing_syms.append(sym)

        if not missing_syms:
            return quotes

        got_live = False
        if not self.offline_mode:
            try:
                df = yf.download(
                    tickers=missing_syms,
                    period="5d",
                    interval="1d",
                    group_by="ticker",
                    threads=True,
                    progress=False,
                    auto_adjust=True,
                )
                if df is not None and not df.empty:
                    for sym in missing_syms:
                        try:
                            sub = df if len(missing_syms) == 1 else df[sym]
                            sub = sub.dropna(subset=["Close"])
                            if sub.empty:
                                continue
                            closes = sub["Close"].tolist()
                            vols = sub["Volume"].fillna(0).tolist()
                            price = float(closes[-1])
                            prev = float(closes[-2]) if len(closes) > 1 else price
                            chg = price - prev
                            chg_pct = (chg / prev * 100.0) if prev else 0.0
                            quotes[sym] = {
                                "symbol": sym,
                                "price": round(price, 2),
                                "prev": round(prev, 2),
                                "change": round(chg, 2),
                                "change_pct": round(chg_pct, 2),
                                "volume": int(vols[-1]) if vols else 0,
                                "source": "LIVE",
                            }
                            got_live = True
                        except Exception as exc:
                            logger.debug("Skipping batch quote parse for %s: %s", sym, exc)
                            continue
            except Exception as exc:
                logger.warning("Batched yf.download failed: %s", exc)

        # Fill any missing symbols via fallback
        for sym in missing_syms:
            if sym not in quotes:
                fb = self._generate_fallback_ohlcv(sym, "2d")
                closes = fb["Close"]
                price = float(closes[-1])
                prev = float(closes[-2]) if len(closes) > 1 else price
                chg = price - prev
                chg_pct = (chg / prev * 100.0) if prev else 0.0
                quotes[sym] = {
                    "symbol": sym,
                    "price": round(price, 2),
                    "prev": round(prev, 2),
                    "change": round(chg, 2),
                    "change_pct": round(chg_pct, 2),
                    "volume": int(fb["Volume"][-1]),
                    "source": "DEMO",
                }

        with self._lock:
            for sym in missing_syms:
                self.last_quotes[sym] = quotes[sym]
                self._quote_ts[sym] = now_mono
            if missing_syms:
                self.data_source = "LIVE" if got_live else "DEMO"
        return quotes

    def get_fundamentals(self, symbol: str) -> dict[str, Any]:
        """Return fundamentals (market cap, P/E, P/B, ROE, 52W High/Low, sector) with SQLite cache."""
        sym = normalize_symbol(symbol)
        if self.repo:
            cached = self.repo.load_fundamentals(sym, max_age_hours=12)
            if cached:
                cached["source"] = "CACHED"
                return cached

        name, sector = get_symbol_meta(sym)
        base = get_base_price(sym)
        info_out: dict[str, Any] = {
            "symbol": sym,
            "long_name": name,
            "sector": sector,
            "market_cap": None,
            "trailing_pe": None,
            "price_to_book": None,
            "dividend_yield": None,
            "roe": None,
            "week52_high": round(base * 1.18, 2),
            "week52_low": round(base * 0.82, 2),
            "source": "DEMO",
        }

        if not self.offline_mode:
            try:
                info = yf.Ticker(sym).info or {}
                if info.get("regularMarketPrice") or info.get("currentPrice") or info.get("marketCap"):
                    info_out.update(
                        {
                            "long_name": info.get("longName") or info.get("shortName") or name,
                            "sector": info.get("sector") or sector,
                            "market_cap": info.get("marketCap"),
                            "trailing_pe": info.get("trailingPE"),
                            "price_to_book": info.get("priceToBook"),
                            "dividend_yield": (
                                round(float(info["dividendYield"]) * 100.0, 2)
                                if info.get("dividendYield") is not None
                                else None
                            ),
                            "roe": (
                                round(float(info["returnOnEquity"]) * 100.0, 2)
                                if info.get("returnOnEquity") is not None
                                else None
                            ),
                            "week52_high": info.get("fiftyTwoWeekHigh") or info_out["week52_high"],
                            "week52_low": info.get("fiftyTwoWeekLow") or info_out["week52_low"],
                            "source": "LIVE",
                        }
                    )
                    if self.repo:
                        self.repo.save_fundamentals(sym, info_out)
            except Exception:
                pass

        return info_out
