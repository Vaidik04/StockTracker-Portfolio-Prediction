"""Thread-safe SQLite WAL database with schema migrations, retention, and JSON migration."""

from __future__ import annotations

import json
import sqlite3
import threading
from datetime import datetime, timedelta
from pathlib import Path

from stock_tracker.config import BASE_DIR, DEFAULT_DB_PATH, DEFAULT_SETTINGS, normalize_symbol
from stock_tracker.logging_config import get_logger

logger = get_logger(__name__)


class Database:
    """Manages SQLite connection, WAL mode, schema migrations, and thread locking."""

    def __init__(self, db_path: str | Path = DEFAULT_DB_PATH) -> None:
        self.db_path = str(db_path)
        self.lock = threading.Lock()
        self.conn = sqlite3.connect(self.db_path, check_same_thread=False)
        self.conn.row_factory = sqlite3.Row
        self._init_schema()

    def _init_schema(self) -> None:
        with self.lock:
            c = self.conn.cursor()
            c.execute("PRAGMA journal_mode=WAL;")
            c.execute("PRAGMA synchronous=NORMAL;")
            c.execute("PRAGMA foreign_keys=ON;")
            c.executescript(
                """
                CREATE TABLE IF NOT EXISTS transactions (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    type TEXT NOT NULL,
                    quantity REAL NOT NULL,
                    price REAL NOT NULL,
                    fees REAL NOT NULL DEFAULT 0.0,
                    date TEXT NOT NULL,
                    notes TEXT DEFAULT ''
                );
                CREATE INDEX IF NOT EXISTS idx_tx_sym_date ON transactions(symbol, date);

                CREATE TABLE IF NOT EXISTS watchlist (
                    symbol TEXT PRIMARY KEY,
                    added_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS alerts (
                    id TEXT PRIMARY KEY,
                    symbol TEXT NOT NULL,
                    condition TEXT NOT NULL,
                    target_price REAL NOT NULL,
                    cooldown_mins INTEGER NOT NULL DEFAULT 60,
                    created_at TEXT NOT NULL,
                    triggered INTEGER NOT NULL DEFAULT 0,
                    last_triggered_at TEXT
                );

                CREATE TABLE IF NOT EXISTS alert_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT NOT NULL,
                    condition TEXT NOT NULL,
                    target_price REAL NOT NULL,
                    triggered_price REAL NOT NULL,
                    ts TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS ohlcv_cache (
                    symbol TEXT NOT NULL,
                    period TEXT NOT NULL,
                    bar_date TEXT NOT NULL,
                    open REAL NOT NULL,
                    high REAL NOT NULL,
                    low REAL NOT NULL,
                    close REAL NOT NULL,
                    volume INTEGER NOT NULL,
                    updated_at TEXT NOT NULL,
                    PRIMARY KEY (symbol, period, bar_date)
                );

                CREATE TABLE IF NOT EXISTS fundamentals_cache (
                    symbol TEXT PRIMARY KEY,
                    long_name TEXT,
                    sector TEXT,
                    market_cap REAL,
                    trailing_pe REAL,
                    price_to_book REAL,
                    dividend_yield REAL,
                    roe REAL,
                    week52_high REAL,
                    week52_low REAL,
                    updated_at TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS price_history (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    symbol TEXT,
                    price REAL,
                    change_pct REAL,
                    volume INTEGER,
                    ts TEXT
                );
                CREATE INDEX IF NOT EXISTS idx_ph_sym_ts ON price_history(symbol, ts);

                CREATE TABLE IF NOT EXISTS app_settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );
                """
            )
            self.conn.commit()
            self._compact_price_history(c)
            self.conn.commit()

    def _compact_price_history(self, cursor: sqlite3.Cursor, keep_days: int = 7) -> None:
        """Trim old high-frequency price ticks older than keep_days to prevent unbounded DB growth."""
        cutoff = (datetime.now() - timedelta(days=keep_days)).isoformat()
        cursor.execute("DELETE FROM price_history WHERE ts < ?", (cutoff,))

    def migrate_legacy_json(self, base_dir: Path = BASE_DIR) -> dict[str, int]:
        """One-time idempotent migration of legacy portfolio.json, watchlist.json, alerts.json, settings.json."""
        migrated = {"transactions": 0, "watchlist": 0, "alerts": 0, "settings": 0}
        with self.lock:
            cur = self.conn.cursor()

            # Portfolio JSON -> transactions (only if transactions table is empty)
            tx_count = cur.execute("SELECT COUNT(*) FROM transactions").fetchone()[0]
            p_path = base_dir / "portfolio.json"
            if tx_count == 0 and p_path.exists():
                try:
                    pdata = json.loads(p_path.read_text(encoding="utf-8") or "{}")
                    if isinstance(pdata, dict):
                        for raw_sym, info in pdata.items():
                            sym = normalize_symbol(raw_sym)
                            shares = float(info.get("shares", 0))
                            buy_p = float(info.get("buy_price", 0))
                            dt = str(info.get("date_added") or datetime.now().isoformat())
                            notes = str(info.get("notes") or "Migrated from portfolio.json")
                            if sym and shares > 0 and buy_p > 0:
                                cur.execute(
                                    "INSERT INTO transactions(symbol,type,quantity,price,fees,date,notes) "
                                    "VALUES(?,?,?,?,?,?,?)",
                                    (sym, "BUY", shares, buy_p, 0.0, dt, notes),
                                )
                                migrated["transactions"] += 1
                except (OSError, ValueError, TypeError) as exc:
                    logger.warning("Skipping legacy portfolio.json migration: %s", exc)

            # Watchlist JSON
            wl_count = cur.execute("SELECT COUNT(*) FROM watchlist").fetchone()[0]
            w_path = base_dir / "watchlist.json"
            if wl_count == 0 and w_path.exists():
                try:
                    wdata = json.loads(w_path.read_text(encoding="utf-8") or "[]")
                    if isinstance(wdata, list):
                        now = datetime.now().isoformat()
                        for raw_sym in wdata:
                            sym = normalize_symbol(str(raw_sym))
                            if sym:
                                cur.execute(
                                    "INSERT OR IGNORE INTO watchlist(symbol, added_at) VALUES(?,?)",
                                    (sym, now),
                                )
                                migrated["watchlist"] += 1
                except (OSError, ValueError, TypeError) as exc:
                    logger.warning("Skipping legacy watchlist.json migration: %s", exc)

            # Alerts JSON
            al_count = cur.execute("SELECT COUNT(*) FROM alerts").fetchone()[0]
            a_path = base_dir / "alerts.json"
            if al_count == 0 and a_path.exists():
                try:
                    adata = json.loads(a_path.read_text(encoding="utf-8") or "{}")
                    if isinstance(adata, dict):
                        for aid, info in adata.items():
                            sym = normalize_symbol(info.get("symbol", ""))
                            cond = info.get("condition", "Above")
                            target = float(info.get("target_price", 0))
                            created = str(info.get("created") or datetime.now().isoformat())
                            trig = 1 if info.get("triggered") else 0
                            if sym and target > 0:
                                cur.execute(
                                    "INSERT OR IGNORE INTO alerts(id,symbol,condition,target_price,created_at,triggered) "
                                    "VALUES(?,?,?,?,?,?)",
                                    (str(aid), sym, cond, target, created, trig),
                                )
                                migrated["alerts"] += 1
                except (OSError, ValueError, TypeError) as exc:
                    logger.warning("Skipping legacy alerts.json migration: %s", exc)

            # Settings JSON
            s_count = cur.execute("SELECT COUNT(*) FROM app_settings").fetchone()[0]
            s_path = base_dir / "settings.json"
            if s_count == 0:
                merged = dict(DEFAULT_SETTINGS)
                if s_path.exists():
                    try:
                        sdata = json.loads(s_path.read_text(encoding="utf-8") or "{}")
                        if isinstance(sdata, dict):
                            merged.update(sdata)
                    except Exception:
                        pass
                for k, v in merged.items():
                    cur.execute(
                        "INSERT OR IGNORE INTO app_settings(key, value) VALUES(?,?)",
                        (k, json.dumps(v)),
                    )
                    migrated["settings"] += 1

            self.conn.commit()
        return migrated

    def close(self) -> None:
        with self.lock:
            self.conn.close()
