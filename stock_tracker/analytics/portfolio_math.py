"""FIFO lot accounting, XIRR, CAGR, Indian STCG/LTCG tax estimator, and portfolio equity curve."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from datetime import datetime
from typing import Any

from stock_tracker.config import get_symbol_meta


@dataclass
class Lot:
    quantity: float
    price: float
    date: datetime


def _parse_dt(val: str | None) -> datetime:
    if not val:
        return datetime.now()
    try:
        return datetime.fromisoformat(val[:19])
    except Exception:
        for fmt in ("%Y-%m-%d", "%d-%m-%Y", "%Y/%m/%d"):
            try:
                return datetime.strptime(val[:10], fmt)
            except Exception:
                continue
    return datetime.now()


def compute_xirr(cashflows: list[tuple[datetime, float]]) -> float | None:
    """Compute annualized XIRR (%) via Newton-Raphson on (date, cashflow) pairs."""
    if len(cashflows) < 2:
        return None
    has_pos = any(cf > 0 for _, cf in cashflows)
    has_neg = any(cf < 0 for _, cf in cashflows)
    if not (has_pos and has_neg):
        return None

    t0 = min(dt for dt, _ in cashflows)
    days = [(dt - t0).days / 365.0 for dt, _ in cashflows]
    amounts = [cf for _, cf in cashflows]

    rate = 0.12
    for _ in range(80):
        f_val = 0.0
        df_val = 0.0
        for d, a in zip(days, amounts):
            base = 1.0 + rate
            if base <= 1e-9:
                base = 1e-9
            f_val += a / (base ** d)
            df_val -= d * a / (base ** (d + 1.0))
        if abs(df_val) < 1e-12:
            break
        new_rate = rate - f_val / df_val
        if abs(new_rate - rate) < 1e-6:
            return round(new_rate * 100.0, 2)
        rate = max(-0.95, min(10.0, new_rate))
    return round(rate * 100.0, 2)


def summarize_portfolio(
    transactions: list[dict[str, Any]],
    live_quotes: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Compute FIFO holdings, realized/unrealized P&L, dividends, XIRR, and Indian STCG/LTCG estimate."""
    lots_by_sym: dict[str, deque[Lot]] = {}
    realized_by_sym: dict[str, float] = {}
    dividends_by_sym: dict[str, float] = {}
    stcg_realized = 0.0
    ltcg_realized = 0.0
    cashflows: list[tuple[datetime, float]] = []

    for tx in transactions:
        sym = tx["symbol"]
        ttype = tx["type"].upper()
        qty = float(tx["quantity"])
        price = float(tx["price"])
        fees = float(tx.get("fees") or 0.0)
        dt = _parse_dt(tx.get("date"))

        lots = lots_by_sym.setdefault(sym, deque())
        if ttype == "BUY":
            eff_price = price + (fees / qty if qty else 0.0)
            lots.append(Lot(quantity=qty, price=eff_price, date=dt))
            cashflows.append((dt, -(qty * price + fees)))
        elif ttype == "SELL":
            rem = qty
            proceeds = qty * price - fees
            cashflows.append((dt, proceeds))
            sell_eff = proceeds / qty if qty else price
            while rem > 1e-9 and lots:
                lot = lots[0]
                take = min(rem, lot.quantity)
                pnl = (sell_eff - lot.price) * take
                realized_by_sym[sym] = realized_by_sym.get(sym, 0.0) + pnl
                if (dt - lot.date).days >= 365:
                    ltcg_realized += pnl
                else:
                    stcg_realized += pnl
                lot.quantity -= take
                rem -= take
                if lot.quantity <= 1e-9:
                    lots.popleft()
        elif ttype == "DIVIDEND":
            div_amt = qty * price
            dividends_by_sym[sym] = dividends_by_sym.get(sym, 0.0) + div_amt
            cashflows.append((dt, div_amt))
        elif ttype == "BONUS":
            lots.append(Lot(quantity=qty, price=0.0, date=dt))
        elif ttype == "SPLIT" and qty > 0:
            for lot in lots:
                lot.quantity *= qty
                lot.price /= qty

    holdings: list[dict[str, Any]] = []
    total_invested = 0.0
    total_value = 0.0
    total_day_pnl = 0.0
    now = datetime.now()

    for sym, lots in lots_by_sym.items():
        shares = sum(lot.quantity for lot in lots)
        if shares <= 1e-6:
            continue
        cost_basis = sum(lot.quantity * lot.price for lot in lots)
        avg_buy = cost_basis / shares
        q = live_quotes.get(sym, {})
        cur_price = float(q.get("price") or avg_buy)
        day_chg = float(q.get("change") or 0.0)
        cur_val = shares * cur_price
        unrealized = cur_val - cost_basis
        unrealized_pct = (unrealized / cost_basis * 100.0) if cost_basis else 0.0
        name, sector = get_symbol_meta(sym)

        total_invested += cost_basis
        total_value += cur_val
        total_day_pnl += shares * day_chg

        holdings.append(
            {
                "symbol": sym,
                "name": name,
                "sector": sector,
                "shares": round(shares, 4),
                "avg_buy": round(avg_buy, 2),
                "current_price": round(cur_price, 2),
                "invested": round(cost_basis, 2),
                "current_value": round(cur_val, 2),
                "unrealized_pnl": round(unrealized, 2),
                "unrealized_pct": round(unrealized_pct, 2),
                "day_pnl": round(shares * day_chg, 2),
                "realized_pnl": round(realized_by_sym.get(sym, 0.0), 2),
                "dividends": round(dividends_by_sym.get(sym, 0.0), 2),
                "first_buy": lots[0].date.strftime("%Y-%m-%d"),
            }
        )

    holdings.sort(key=lambda h: h["current_value"], reverse=True)
    if total_value > 0:
        cashflows_with_terminal = cashflows + [(now, total_value)]
    else:
        cashflows_with_terminal = cashflows

    xirr = compute_xirr(cashflows_with_terminal)
    total_unrealized = total_value - total_invested
    total_realized = sum(realized_by_sym.values())
    total_dividends = sum(dividends_by_sym.values())
    total_pnl_pct = (total_unrealized / total_invested * 100.0) if total_invested else 0.0

    # Indian FY24-25 equity tax rules estimate: STCG 20%, LTCG 12.5% above Rs 1.25L exemption
    est_stcg_tax = max(0.0, stcg_realized) * 0.20
    est_ltcg_tax = max(0.0, ltcg_realized - 125_000.0) * 0.125

    best = max(holdings, key=lambda h: h["unrealized_pct"], default=None)
    worst = min(holdings, key=lambda h: h["unrealized_pct"], default=None)

    return {
        "holdings": holdings,
        "summary": {
            "invested": round(total_invested, 2),
            "current_value": round(total_value, 2),
            "unrealized_pnl": round(total_unrealized, 2),
            "unrealized_pct": round(total_pnl_pct, 2),
            "day_pnl": round(total_day_pnl, 2),
            "realized_pnl": round(total_realized, 2),
            "dividends": round(total_dividends, 2),
            "xirr": xirr,
            "holdings_count": len(holdings),
            "best": f"{best['symbol']} ({best['unrealized_pct']:+.1f}%)" if best else "–",
            "worst": f"{worst['symbol']} ({worst['unrealized_pct']:+.1f}%)" if worst else "–",
            "stcg_realized": round(stcg_realized, 2),
            "ltcg_realized": round(ltcg_realized, 2),
            "est_tax": round(est_stcg_tax + est_ltcg_tax, 2),
        },
    }


def compute_portfolio_curve(
    holdings: list[dict[str, Any]],
    ohlcv_by_sym: dict[str, dict[str, Any]],
    benchmark_ohlcv: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Reconstruct actual historical portfolio market value vs. Nifty 50 normalized to 100."""
    if not holdings:
        return {"dates": [], "portfolio_value": [], "portfolio_norm": [], "benchmark_norm": []}

    date_sets = [set(ohlcv_by_sym[h["symbol"]]["index"]) for h in holdings if h["symbol"] in ohlcv_by_sym]
    if not date_sets:
        return {"dates": [], "portfolio_value": [], "portfolio_norm": [], "benchmark_norm": []}

    common_dates = sorted(set.intersection(*date_sets))
    if not common_dates:
        return {"dates": [], "portfolio_value": [], "portfolio_norm": [], "benchmark_norm": []}

    price_maps = {
        sym: dict(zip(d["index"], d["Close"]))
        for sym, d in ohlcv_by_sym.items()
    }
    values = []
    for dt in common_dates:
        v = sum(h["shares"] * price_maps[h["symbol"]][dt] for h in holdings if h["symbol"] in price_maps)
        values.append(round(v, 2))

    base_v = values[0] or 1.0
    p_norm = [round(v / base_v * 100.0, 2) for v in values]

    b_norm: list[float] = []
    if benchmark_ohlcv and benchmark_ohlcv.get("index"):
        b_map = dict(zip(benchmark_ohlcv["index"], benchmark_ohlcv["Close"]))
        b_vals = [b_map.get(dt) for dt in common_dates]
        valid = [x for x in b_vals if x is not None]
        if valid:
            b0 = valid[0] or 1.0
            last = b0
            for x in b_vals:
                if x is not None:
                    last = x
                b_norm.append(round(last / b0 * 100.0, 2))

    return {
        "dates": common_dates,
        "portfolio_value": values,
        "portfolio_norm": p_norm,
        "benchmark_norm": b_norm,
    }
