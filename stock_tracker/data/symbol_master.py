"""NSE/BSE symbol master and instant autocomplete search."""

from __future__ import annotations

from stock_tracker.config import INDICES, NIFTY50_STOCKS


def search_symbols(query: str, limit: int = 12) -> list[dict[str, str]]:
    """Search known Indian equities and indices by ticker, company name, or sector."""
    q = (query or "").strip().lower()
    results: list[dict[str, str]] = []

    if not q:
        for sym, name, sec, _px in NIFTY50_STOCKS[:limit]:
            results.append({"symbol": sym, "name": name, "sector": sec, "type": "EQUITY"})
        return results

    for sym, name, sec, _px in NIFTY50_STOCKS:
        if q in sym.lower() or q in name.lower() or q in sec.lower():
            results.append({"symbol": sym, "name": name, "sector": sec, "type": "EQUITY"})
            if len(results) >= limit:
                return results

    for sym, name, _ic, _px, _g in INDICES:
        if q in sym.lower() or q in name.lower():
            results.append({"symbol": sym, "name": name, "sector": "Index", "type": "INDEX"})
            if len(results) >= limit:
                return results

    return results
