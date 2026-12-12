"""Repository layer for transactions, watchlist, alerts, caches, and settings."""

from __future__ import annotations

import json
from datetime import datetime, timedelta
from typing import Any

from stock_tracker.config import DEFAULT_SETTINGS, normalize_symbol
from stock_tracker.storage.db import Database


class StockRepository:
    """Thread-safe CRUD operations backed by Database."""

    def __init__(self, db: Database) -> None:
        self.db = db

    # ── Transactions ──────────────────────────────────────────────────────────
    def add_transaction(
        self,
        symbol: str,
        tx_type: str,
        quantity: float,
        price: float,
        fees: float = 0.0,
        date: str | None = None,
        notes: str = "",
    ) -> int:
        sym = normalize_symbol(symbol)
        ttype = tx_type.upper().strip()
        if ttype not in {"BUY", "SELL", "DIVIDEND", "SPLIT", "BONUS"}:
            raise ValueError(f"Unsupported transaction type: {tx_type}")
        if quantity <= 0 or price < 0:
            raise ValueError("Quantity must be positive and price non-negative")
        dt = date or datetime.now().isoformat(timespec="seconds")
        with self.db.lock:
            cur = self.db.conn.execute(
                "INSERT INTO transactions(symbol,type,quantity,price,fees,date,notes) "
                "VALUES(?,?,?,?,?,?,?)",
                (sym, ttype, float(quantity), float(price), float(fees), dt, notes),
            )
            self.db.conn.commit()
            return int(cur.lastrowid)

    def delete_transaction(self, tx_id: int) -> bool:
        with self.db.lock:
            cur = self.db.conn.execute("DELETE FROM transactions WHERE id = ?", (tx_id,))
            self.db.conn.commit()
            return cur.rowcount > 0

    def delete_symbol_transactions(self, symbol: str) -> int:
        sym = normalize_symbol(symbol)
        with self.db.lock:
            cur = self.db.conn.execute("DELETE FROM transactions WHERE symbol = ?", (sym,))
            self.db.conn.commit()
            return cur.rowcount

    def list_transactions(self, symbol: str | None = None) -> list[dict[str, Any]]:
        with self.db.lock:
            if symbol:
                sym = normalize_symbol(symbol)
                rows = self.db.conn.execute(
                    "SELECT * FROM transactions WHERE symbol = ? ORDER BY date ASC, id ASC",
                    (sym,),
                ).fetchall()
            else:
                rows = self.db.conn.execute(
                    "SELECT * FROM transactions ORDER BY date ASC, id ASC"
                ).fetchall()
        return [dict(r) for r in rows]

    # ── Watchlist ─────────────────────────────────────────────────────────────
    def get_watchlist(self) -> list[str]:
        with self.db.lock:
            rows = self.db.conn.execute(
                "SELECT symbol FROM watchlist ORDER BY added_at ASC"
            ).fetchall()
        return [r["symbol"] for r in rows]

    def add_watchlist(self, symbol: str) -> str:
        sym = normalize_symbol(symbol)
        if not sym:
            raise ValueError("Symbol cannot be empty")
        with self.db.lock:
            self.db.conn.execute(
                "INSERT OR IGNORE INTO watchlist(symbol, added_at) VALUES(?,?)",
                (sym, datetime.now().isoformat(timespec="seconds")),
            )
            self.db.conn.commit()
        return sym

    def remove_watchlist(self, symbol: str) -> bool:
        sym = normalize_symbol(symbol)
        with self.db.lock:
            cur = self.db.conn.execute("DELETE FROM watchlist WHERE symbol = ?", (sym,))
            self.db.conn.commit()
            return cur.rowcount > 0

    # ── Alerts ────────────────────────────────────────────────────────────────
    def list_alerts(self) -> list[dict[str, Any]]:
        with self.db.lock:
            rows = self.db.conn.execute(
                "SELECT * FROM alerts ORDER BY created_at DESC"
            ).fetchall()
        return [dict(r) for r in rows]

    def add_alert(
        self,
        symbol: str,
        condition: str,
        target_price: float,
        cooldown_mins: int = 60,
    ) -> dict[str, Any]:
        sym = normalize_symbol(symbol)
        if not sym or target_price <= 0:
            raise ValueError("Valid symbol and positive target value required")
        aid = f"{sym}_{condition}_{target_price:.2f}_{int(datetime.now().timestamp() * 1000)}"
        created = datetime.now().isoformat(timespec="seconds")
        with self.db.lock:
            self.db.conn.execute(
                "INSERT INTO alerts(id,symbol,condition,target_price,cooldown_mins,created_at,triggered) "
                "VALUES(?,?,?,?,?,?,0)",
                (aid, sym, condition, float(target_price), int(cooldown_mins), created),
            )
            self.db.conn.commit()
        return {
            "id": aid,
            "symbol": sym,
            "condition": condition,
            "target_price": float(target_price),
            "cooldown_mins": int(cooldown_mins),
            "created_at": created,
            "triggered": 0,
        }

    def remove_alert(self, alert_id: str) -> bool:
        with self.db.lock:
            cur = self.db.conn.execute("DELETE FROM alerts WHERE id = ?", (alert_id,))
            self.db.conn.commit()
            return cur.rowcount > 0

    def mark_alert_triggered(self, alert: dict[str, Any], triggered_price: float) -> None:
        now = datetime.now().isoformat(timespec="seconds")
        with self.db.lock:
            self.db.conn.execute(
                "UPDATE alerts SET triggered = 1, last_triggered_at = ? WHERE id = ?",
                (now, alert["id"]),
            )
            self.db.conn.execute(
                "INSERT INTO alert_history(symbol,condition,target_price,triggered_price,ts) "
                "VALUES(?,?,?,?,?)",
                (alert["symbol"], alert["condition"], alert["target_price"], triggered_price, now),
            )
            self.db.conn.commit()

    def list_alert_history(self, limit: int = 50) -> list[dict[str, Any]]:
        with self.db.lock:
            rows = self.db.conn.execute(
                "SELECT * FROM alert_history ORDER BY ts DESC LIMIT ?", (limit,)
            ).fetchall()
        return [dict(r) for r in rows]

    # ── OHLCV & Fundamentals Cache ────────────────────────────────────────────
    def save_ohlcv(self, symbol: str, period: str, data: dict[str, list[Any]]) -> None:
        sym = normalize_symbol(symbol)
        dates = data.get("index", [])
        if not dates:
            return
        now = datetime.now().isoformat(timespec="seconds")
        rows = [
            (
                sym,
                period,
                str(dates[i]),
                float(data["Open"][i]),
                float(data["High"][i]),
                float(data["Low"][i]),
                float(data["Close"][i]),
                int(data["Volume"][i]),
                now,
            )
            for i in range(len(dates))
        ]
        with self.db.lock:
            self.db.conn.execute(
                "DELETE FROM ohlcv_cache WHERE symbol = ? AND period = ?", (sym, period)
            )
            self.db.conn.executemany(
                "INSERT INTO ohlcv_cache(symbol,period,bar_date,open,high,low,close,volume,updated_at) "
                "VALUES(?,?,?,?,?,?,?,?,?)",
                rows,
            )
            self.db.conn.commit()

    def load_ohlcv(self, symbol: str, period: str, max_age_minutes: int = 15) -> dict[str, list[Any]] | None:
        sym = normalize_symbol(symbol)
        with self.db.lock:
            rows = self.db.conn.execute(
                "SELECT bar_date, open, high, low, close, volume, updated_at "
                "FROM ohlcv_cache WHERE symbol = ? AND period = ? ORDER BY bar_date ASC",
                (sym, period),
            ).fetchall()
        if not rows:
            return None
        try:
            updated = datetime.fromisoformat(rows[0]["updated_at"])
            if datetime.now() - updated > timedelta(minutes=max_age_minutes):
                return None
        except Exception:
            return None
        return {
            "index": [r["bar_date"] for r in rows],
            "Open": [r["open"] for r in rows],
            "High": [r["high"] for r in rows],
            "Low": [r["low"] for r in rows],
            "Close": [r["close"] for r in rows],
            "Volume": [r["volume"] for r in rows],
        }

    def save_fundamentals(self, symbol: str, info: dict[str, Any]) -> None:
        sym = normalize_symbol(symbol)
        now = datetime.now().isoformat(timespec="seconds")
        with self.db.lock:
            self.db.conn.execute(
                """
                INSERT INTO fundamentals_cache(
                    symbol,long_name,sector,market_cap,trailing_pe,price_to_book,
                    dividend_yield,roe,week52_high,week52_low,updated_at
                ) VALUES(?,?,?,?,?,?,?,?,?,?,?)
                ON CONFLICT(symbol) DO UPDATE SET
                    long_name=excluded.long_name,
                    sector=excluded.sector,
                    market_cap=excluded.market_cap,
                    trailing_pe=excluded.trailing_pe,
                    price_to_book=excluded.price_to_book,
                    dividend_yield=excluded.dividend_yield,
                    roe=excluded.roe,
                    week52_high=excluded.week52_high,
                    week52_low=excluded.week52_low,
                    updated_at=excluded.updated_at
                """,
                (
                    sym,
                    info.get("long_name"),
                    info.get("sector"),
                    info.get("market_cap"),
                    info.get("trailing_pe"),
                    info.get("price_to_book"),
                    info.get("dividend_yield"),
                    info.get("roe"),
                    info.get("week52_high"),
                    info.get("week52_low"),
                    now,
                ),
            )
            self.db.conn.commit()

    def load_fundamentals(self, symbol: str, max_age_hours: int = 12) -> dict[str, Any] | None:
        sym = normalize_symbol(symbol)
        with self.db.lock:
            row = self.db.conn.execute(
                "SELECT * FROM fundamentals_cache WHERE symbol = ?", (sym,)
            ).fetchone()
        if not row:
            return None
        try:
            updated = datetime.fromisoformat(row["updated_at"])
            if datetime.now() - updated > timedelta(hours=max_age_hours):
                return None
        except Exception:
            return None
        return dict(row)

    # ── Settings ──────────────────────────────────────────────────────────────
    def get_settings(self) -> dict[str, Any]:
        res = dict(DEFAULT_SETTINGS)
        with self.db.lock:
            rows = self.db.conn.execute("SELECT key, value FROM app_settings").fetchall()
        for r in rows:
            try:
                res[r["key"]] = json.loads(r["value"])
            except Exception:
                res[r["key"]] = r["value"]
        return res

    def update_settings(self, updates: dict[str, Any]) -> dict[str, Any]:
        with self.db.lock:
            for k, v in updates.items():
                self.db.conn.execute(
                    "INSERT INTO app_settings(key, value) VALUES(?,?) "
                    "ON CONFLICT(key) DO UPDATE SET value=excluded.value",
                    (k, json.dumps(v)),
                )
            self.db.conn.commit()
        return self.get_settings()
