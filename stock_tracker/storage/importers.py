"""CSV/Excel portfolio importers (Zerodha, Groww, Upstox, generic) and multi-format exporters."""

from __future__ import annotations

import csv
import io
import json
from typing import Any

import pandas as pd

from stock_tracker.config import normalize_symbol
from stock_tracker.storage.repositories import StockRepository

MAX_CSV_BYTES = 2 * 1024 * 1024


def import_portfolio_csv(repo: StockRepository, csv_text: str) -> dict[str, Any]:
    """Import holdings from generic, Zerodha Console, Groww, or Upstox CSV content."""
    if not csv_text or not csv_text.strip():
        raise ValueError("CSV content is empty")
    if len(csv_text.encode("utf-8")) > MAX_CSV_BYTES:
        raise ValueError("CSV file exceeds 2 MB limit")
    reader = csv.DictReader(io.StringIO(csv_text.strip()))
    if not reader.fieldnames:
        raise ValueError("CSV file has no header row")

    cols = {c.strip().lower(): c for c in reader.fieldnames}
    imported = 0
    skipped = 0

    for row in reader:
        # Detect symbol column across broker formats
        sym_raw = (
            row.get(cols.get("symbol", ""), "")
            or row.get(cols.get("instrument", ""), "")
            or row.get(cols.get("tradingsymbol", ""), "")
            or row.get(cols.get("stock name", ""), "")
        ).strip()
        exch = (row.get(cols.get("exchange", ""), "") or "NSE").strip()

        qty_raw = (
            row.get(cols.get("shares", ""), "")
            or row.get(cols.get("qty.", ""), "")
            or row.get(cols.get("qty", ""), "")
            or row.get(cols.get("quantity", ""), "")
        ).strip()

        price_raw = (
            row.get(cols.get("purchase price", ""), "")
            or row.get(cols.get("avg. cost", ""), "")
            or row.get(cols.get("avg price", ""), "")
            or row.get(cols.get("buy_price", ""), "")
            or row.get(cols.get("average price", ""), "")
        ).strip()

        date_raw = (
            row.get(cols.get("purchase date", ""), "")
            or row.get(cols.get("date", ""), "")
        ).strip()

        try:
            qty = float(qty_raw.replace(",", ""))
            price = float(price_raw.replace(",", "").replace("₹", ""))
            sym = normalize_symbol(sym_raw, exchange=exch)
            if not sym or qty <= 0 or price <= 0:
                skipped += 1
                continue
            repo.add_transaction(
                symbol=sym,
                tx_type="BUY",
                quantity=qty,
                price=price,
                date=date_raw or None,
                notes=f"CSV Import ({exch})",
            )
            imported += 1
        except Exception:
            skipped += 1

    return {"imported": imported, "skipped": skipped}


def export_records(records: list[dict[str, Any]], fmt: str) -> tuple[bytes, str, str]:
    """Serialize records into (bytes, media_type, file_extension) for csv/json/xlsx."""
    fmt_l = fmt.lower().strip()
    if fmt_l == "json":
        return json.dumps(records, indent=2, default=str).encode("utf-8"), "application/json", "json"

    df = pd.DataFrame(records)
    if fmt_l == "csv":
        return df.to_csv(index=False).encode("utf-8"), "text/csv", "csv"

    if fmt_l == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as writer:
            df.to_excel(writer, index=False, sheet_name="Data")
        return (
            buf.getvalue(),
            "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            "xlsx",
        )

    raise ValueError(f"Unsupported export format: {fmt}")
