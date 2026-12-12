"""FastAPI backend serving the Indian Stock Tracker Pro API and Web UI."""

from __future__ import annotations

from contextlib import asynccontextmanager
from pathlib import Path
from typing import Any, Literal

from fastapi import FastAPI, HTTPException, Query, Response
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from stock_tracker.alerts.engine import AlertEngine
from stock_tracker.analytics.backtester import run_backtest
from stock_tracker.analytics.indicators import (
    calc_bollinger,
    calc_ema,
    calc_macd,
    calc_rsi,
    calc_sma,
    calc_supertrend,
    calc_vwap,
    detect_support_resistance,
)
from stock_tracker.analytics.portfolio_math import compute_portfolio_curve, summarize_portfolio
from stock_tracker.analytics.risk import analyze_portfolio_risk
from stock_tracker.analytics.screener import run_screener
from stock_tracker.config import (
    DEFAULT_DB_PATH,
    INDICES,
    NIFTY50_STOCKS,
    SECTORS,
    is_indian_market_open,
    normalize_symbol,
)
from stock_tracker.data.news_provider import fetch_market_news
from stock_tracker.data.provider import MarketDataProvider
from stock_tracker.data.symbol_master import search_symbols
from stock_tracker.ml.forecaster import StockForecaster
from stock_tracker.storage.db import Database
from stock_tracker.storage.importers import export_records, import_portfolio_csv
from stock_tracker.storage.repositories import StockRepository

STATIC_DIR = Path(__file__).resolve().parent / "static"


class TransactionIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=24)
    type: Literal["BUY", "SELL", "DIVIDEND", "SPLIT", "BONUS"] = "BUY"
    quantity: float = Field(gt=0)
    price: float = Field(ge=0)
    fees: float = Field(default=0.0, ge=0)
    date: str | None = None
    notes: str = Field(default="", max_length=200)


class CsvImportIn(BaseModel):
    csv_text: str = Field(min_length=1)


class WatchlistIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=24)


class AlertIn(BaseModel):
    symbol: str = Field(min_length=1, max_length=24)
    condition: Literal["Above", "Below", "Change >= %"] = "Above"
    target_price: float = Field(gt=0)
    cooldown_mins: int = Field(default=60, ge=1, le=10080)


class SettingsIn(BaseModel):
    dark_mode: bool | None = None
    notifications: bool | None = None
    sound: bool | None = None
    update_interval: int | None = Field(default=None, ge=5, le=3600)
    telegram_bot_token: str | None = Field(default=None, max_length=200)
    telegram_chat_id: str | None = Field(default=None, max_length=100)
    webhook_url: str | None = Field(default=None, max_length=500)


class BacktestIn(BaseModel):
    symbol: str = "RELIANCE.NS"
    period: Literal["1mo", "3mo", "6mo", "1y", "2y", "3y", "5y", "ytd", "max"] = "2y"
    strategy: Literal["MA Crossover", "RSI Reversal", "MACD Signal", "Bollinger Breakout", "Supertrend"] = "MA Crossover"
    capital: float = Field(default=100_000.0, gt=0)
    fast: int = Field(default=10, gt=0)
    slow: int = Field(default=30, gt=0)
    stop_loss_pct: float = Field(default=0.0, ge=0, le=95)
    take_profit_pct: float = Field(default=0.0, ge=0, le=1000)
    slippage_pct: float = Field(default=0.05, ge=0, le=5)
    brokerage_pct: float = Field(default=0.10, ge=0, le=5)


def create_app(
    db_path: str | Path = DEFAULT_DB_PATH,
    offline_mode: bool = False,
    models_dir: Path | None = None,
) -> FastAPI:
    db = Database(db_path)
    db.migrate_legacy_json()
    repo = StockRepository(db)
    provider = MarketDataProvider(repo=repo, offline_mode=offline_mode)
    forecaster = StockForecaster(models_dir=models_dir) if models_dir else StockForecaster()
    alert_engine = AlertEngine(repo=repo)

    @asynccontextmanager
    async def lifespan(_app: FastAPI):
        try:
            yield
        finally:
            db.close()

    app = FastAPI(title="Indian Stock Tracker Pro", version="3.0.0", lifespan=lifespan)

    app.state.db = db
    app.state.repo = repo
    app.state.provider = provider
    app.state.forecaster = forecaster
    app.state.alert_engine = alert_engine

    if STATIC_DIR.exists():
        app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(STATIC_DIR / "index.html")

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        return {
            "status": "ok",
            "version": "3.0.0",
            "data_source": provider.data_source,
            "market_open": is_indian_market_open(),
            "ml_trained": forecaster.is_trained,
        }

    @app.get("/api/symbols/search")
    def api_symbol_search(q: str = "", limit: int = 12) -> list[dict[str, str]]:
        return search_symbols(q, limit=limit)

    @app.get("/api/dashboard")
    def api_dashboard() -> dict[str, Any]:
        watchlist = repo.get_watchlist()
        txs = repo.list_transactions()
        tx_syms = {t["symbol"] for t in txs}
        idx_syms = [s for s, *_ in INDICES]
        sec_reps = [syms[0] for syms in SECTORS.values() if syms]

        all_syms = list(set(idx_syms + watchlist + list(tx_syms) + sec_reps))
        quotes = provider.get_batch_quotes(all_syms)
        triggered = alert_engine.evaluate(quotes)

        indices_out = []
        for sym, name, icon, _fb, is_global in INDICES:
            q = quotes.get(sym, {})
            indices_out.append(
                {
                    "symbol": sym,
                    "name": name,
                    "icon": icon,
                    "is_global": is_global,
                    "price": q.get("price"),
                    "change": q.get("change", 0.0),
                    "change_pct": q.get("change_pct", 0.0),
                }
            )

        portfolio_data = summarize_portfolio(txs, quotes)
        holdings = portfolio_data["holdings"]
        ohlcv_map = {h["symbol"]: provider.get_ohlcv(h["symbol"], "3mo") for h in holdings}
        bench = provider.get_ohlcv("^NSEI", "3mo") if holdings else None
        curve = compute_portfolio_curve(holdings, ohlcv_map, bench)

        sector_heatmap = []
        for sec, syms in SECTORS.items():
            rep = syms[0]
            q = quotes.get(rep, {})
            sector_heatmap.append(
                {
                    "sector": sec,
                    "rep_symbol": rep,
                    "change_pct": q.get("change_pct", 0.0),
                }
            )

        return {
            "data_source": provider.data_source,
            "market_open": is_indian_market_open(),
            "indices": indices_out,
            "portfolio": portfolio_data,
            "portfolio_curve": curve,
            "sector_heatmap": sector_heatmap,
            "triggered_alerts": triggered,
            "watchlist_quotes": [quotes[s] for s in watchlist if s in quotes],
        }

    # ── Portfolio ─────────────────────────────────────────────────────────────
    @app.get("/api/portfolio")
    def api_get_portfolio() -> dict[str, Any]:
        txs = repo.list_transactions()
        syms = list({t["symbol"] for t in txs})
        quotes = provider.get_batch_quotes(syms) if syms else {}
        data = summarize_portfolio(txs, quotes)
        data["transactions"] = list(reversed(txs))
        return data

    @app.post("/api/portfolio/tx")
    def api_add_tx(payload: TransactionIn) -> dict[str, Any]:
        try:
            tx_id = repo.add_transaction(
                symbol=payload.symbol,
                tx_type=payload.type,
                quantity=payload.quantity,
                price=payload.price,
                fees=payload.fees,
                date=payload.date,
                notes=payload.notes,
            )
            return {"id": tx_id, "status": "added"}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.delete("/api/portfolio/tx/{tx_id}")
    def api_del_tx(tx_id: int) -> dict[str, Any]:
        if not repo.delete_transaction(tx_id):
            raise HTTPException(status_code=404, detail="Transaction not found")
        return {"status": "deleted"}

    @app.delete("/api/portfolio/symbol/{symbol}")
    def api_del_symbol(symbol: str) -> dict[str, Any]:
        cnt = repo.delete_symbol_transactions(symbol)
        return {"deleted": cnt}

    @app.post("/api/portfolio/import-csv")
    def api_import_csv(payload: CsvImportIn) -> dict[str, Any]:
        try:
            return import_portfolio_csv(repo, payload.csv_text)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    # ── Watchlist ─────────────────────────────────────────────────────────────
    @app.get("/api/watchlist")
    def api_get_watchlist() -> list[dict[str, Any]]:
        syms = repo.get_watchlist()
        quotes = provider.get_batch_quotes(syms) if syms else {}
        out = []
        for s in syms:
            q = quotes.get(s, {"symbol": s, "price": 0, "change": 0, "change_pct": 0, "volume": 0})
            fund = provider.get_fundamentals(s)
            out.append({**q, **fund})
        return out

    @app.post("/api/watchlist")
    def api_add_watchlist(payload: WatchlistIn) -> dict[str, Any]:
        try:
            sym = repo.add_watchlist(payload.symbol)
            return {"symbol": sym}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.delete("/api/watchlist/{symbol}")
    def api_del_watchlist(symbol: str) -> dict[str, Any]:
        if not repo.remove_watchlist(symbol):
            raise HTTPException(status_code=404, detail="Symbol not in watchlist")
        return {"status": "removed"}

    # ── Alerts ────────────────────────────────────────────────────────────────
    @app.get("/api/alerts")
    def api_get_alerts() -> dict[str, Any]:
        alerts = repo.list_alerts()
        syms = list({a["symbol"] for a in alerts})
        quotes = provider.get_batch_quotes(syms) if syms else {}
        for a in alerts:
            q = quotes.get(a["symbol"], {})
            a["current_price"] = q.get("price")
        return {"alerts": alerts, "history": repo.list_alert_history()}

    @app.post("/api/alerts")
    def api_add_alert(payload: AlertIn) -> dict[str, Any]:
        try:
            return repo.add_alert(
                symbol=payload.symbol,
                condition=payload.condition,
                target_price=payload.target_price,
                cooldown_mins=payload.cooldown_mins,
            )
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.delete("/api/alerts/{alert_id}")
    def api_del_alert(alert_id: str) -> dict[str, Any]:
        if not repo.remove_alert(alert_id):
            raise HTTPException(status_code=404, detail="Alert not found")
        return {"status": "deleted"}

    # ── Technical Analysis ────────────────────────────────────────────────────
    @app.get("/api/analysis/{symbol}")
    def api_analysis(symbol: str, period: str = "6mo") -> dict[str, Any]:
        sym = normalize_symbol(symbol)
        if not sym:
            raise HTTPException(status_code=400, detail="Invalid symbol")
        try:
            ohlcv = provider.get_ohlcv(sym, period=period)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))
        closes = ohlcv["Close"]
        highs = ohlcv["High"]
        lows = ohlcv["Low"]
        vols = ohlcv["Volume"]

        sma20 = calc_sma(closes, 20)
        sma50 = calc_sma(closes, 50)
        ema9 = calc_ema(closes, 9)
        ema21 = calc_ema(closes, 21)
        bb_mid, bb_up, bb_lo = calc_bollinger(closes)
        rsi = calc_rsi(closes)
        macd_l, sig_l, macd_h = calc_macd(closes)
        st_vals, st_dir = calc_supertrend(highs, lows, closes)
        vwap = calc_vwap(highs, lows, closes, vols)
        sr = detect_support_resistance(closes)
        fund = provider.get_fundamentals(sym)

        return {
            "symbol": sym,
            "period": period,
            "ohlcv": ohlcv,
            "indicators": {
                "sma20": sma20,
                "sma50": sma50,
                "ema9": ema9,
                "ema21": ema21,
                "bb_mid": bb_mid,
                "bb_up": bb_up,
                "bb_lo": bb_lo,
                "rsi": rsi,
                "macd": macd_l,
                "macd_signal": sig_l,
                "macd_hist": macd_h,
                "supertrend": st_vals,
                "supertrend_dir": st_dir,
                "vwap": vwap,
                "support_resistance": sr,
            },
            "fundamentals": fund,
        }

    # ── ML Forecast ───────────────────────────────────────────────────────────
    @app.post("/api/ml/train")
    def api_ml_train() -> dict[str, Any]:
        train_syms = [s[0] for s in NIFTY50_STOCKS[:10]]
        series = []
        for s in train_syms:
            d = provider.get_ohlcv(s, period="2y")
            if d.get("Close") and len(d["Close"]) >= 60:
                series.append(d["Close"])
        try:
            metrics = forecaster.train(series)
            return {"status": "trained", "metrics": metrics}
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    @app.get("/api/ml/predict/{symbol}")
    def api_ml_predict(symbol: str, horizon: int = Query(default=7, ge=1, le=30)) -> dict[str, Any]:
        sym = normalize_symbol(symbol)
        d = provider.get_ohlcv(sym, period="1y")
        try:
            res = forecaster.predict(d["Close"], horizon=horizon)
            res["symbol"] = sym
            res["source"] = d.get("source", "DEMO")
            return res
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    # ── Backtest ──────────────────────────────────────────────────────────────
    @app.post("/api/backtest")
    def api_backtest(payload: BacktestIn) -> dict[str, Any]:
        sym = normalize_symbol(payload.symbol)
        ohlcv = provider.get_ohlcv(sym, period=payload.period)
        try:
            res = run_backtest(
                ohlcv=ohlcv,
                strategy=payload.strategy,
                capital=payload.capital,
                fast=payload.fast,
                slow=payload.slow,
                stop_loss_pct=payload.stop_loss_pct,
                take_profit_pct=payload.take_profit_pct,
                slippage_pct=payload.slippage_pct,
                brokerage_pct=payload.brokerage_pct,
            )
            res["symbol"] = sym
            res["strategy"] = payload.strategy
            return res
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    # ── Risk ──────────────────────────────────────────────────────────────────
    @app.get("/api/risk")
    def api_risk() -> dict[str, Any]:
        txs = repo.list_transactions()
        syms = list({t["symbol"] for t in txs})
        if not syms:
            raise HTTPException(status_code=400, detail="Add holdings to portfolio first")
        quotes = provider.get_batch_quotes(syms)
        holdings = summarize_portfolio(txs, quotes)["holdings"]
        ohlcv_map = {h["symbol"]: provider.get_ohlcv(h["symbol"], "1y") for h in holdings}
        bench = provider.get_ohlcv("^NSEI", "1y")
        try:
            return analyze_portfolio_risk(holdings, ohlcv_map, bench)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

    # ── Screener & News ───────────────────────────────────────────────────────
    @app.get("/api/screener")
    def api_screener(
        sector: str = "All",
        direction: str = "All",
        min_price: float = 0.0,
        max_price: float = 1e9,
        min_rsi: float = 0.0,
        max_rsi: float = 100.0,
    ) -> list[dict[str, Any]]:
        return run_screener(
            provider=provider,
            sector=sector,
            direction=direction,
            min_price=min_price,
            max_price=max_price,
            min_rsi=min_rsi,
            max_rsi=max_rsi,
        )

    @app.get("/api/news")
    def api_news() -> list[dict[str, Any]]:
        return fetch_market_news(offline_mode=provider.offline_mode)

    # ── Export & Settings ─────────────────────────────────────────────────────
    @app.get("/api/export/{source}/{fmt}")
    def api_export(source: str, fmt: str) -> Response:
        if source == "portfolio":
            txs = repo.list_transactions()
            syms = list({t["symbol"] for t in txs})
            quotes = provider.get_batch_quotes(syms) if syms else {}
            records = summarize_portfolio(txs, quotes)["holdings"]
        elif source == "transactions":
            records = repo.list_transactions()
        elif source == "watchlist":
            syms = repo.get_watchlist()
            quotes = provider.get_batch_quotes(syms) if syms else {}
            records = [quotes[s] for s in syms if s in quotes]
        elif source == "alerts":
            records = repo.list_alerts()
        else:
            raise HTTPException(status_code=400, detail="Invalid export source")

        try:
            raw, media_type, ext = export_records(records, fmt)
        except ValueError as e:
            raise HTTPException(status_code=400, detail=str(e))

        return Response(
            content=raw,
            media_type=media_type,
            headers={"Content-Disposition": f'attachment; filename="{source}.{ext}"'},
        )

    @app.get("/api/settings")
    def api_get_settings() -> dict[str, Any]:
        return repo.get_settings()

    @app.post("/api/settings")
    def api_save_settings(payload: SettingsIn) -> dict[str, Any]:
        updates = payload.model_dump(exclude_none=True)
        return repo.update_settings(updates)

    return app
