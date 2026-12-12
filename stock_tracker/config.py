"""Configuration, constants, Indian equity universe, and symbol normalization."""

from __future__ import annotations

from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent
DEFAULT_DB_PATH = BASE_DIR / "stock_tracker.db"
MODELS_DIR = BASE_DIR / "models"

NIFTY50_STOCKS: list[tuple[str, str, str, float]] = [
    ("RELIANCE.NS", "Reliance Industries Ltd", "Oil & Gas", 2547.0),
    ("TCS.NS", "Tata Consultancy Services Ltd", "IT Services", 3420.0),
    ("HDFCBANK.NS", "HDFC Bank Ltd", "Banking", 1635.0),
    ("INFY.NS", "Infosys Ltd", "IT Services", 1389.0),
    ("ICICIBANK.NS", "ICICI Bank Ltd", "Banking", 965.0),
    ("HINDUNILVR.NS", "Hindustan Unilever Ltd", "FMCG", 2456.0),
    ("ITC.NS", "ITC Ltd", "FMCG", 445.0),
    ("SBIN.NS", "State Bank of India", "Banking", 548.0),
    ("BHARTIARTL.NS", "Bharti Airtel Ltd", "Telecom", 912.0),
    ("MARUTI.NS", "Maruti Suzuki India Ltd", "Auto", 10420.0),
    ("KOTAKBANK.NS", "Kotak Mahindra Bank Ltd", "Banking", 1745.0),
    ("BAJFINANCE.NS", "Bajaj Finance Ltd", "NBFC", 6485.0),
    ("SUNPHARMA.NS", "Sun Pharmaceutical Industries", "Pharma", 1198.0),
    ("TATAMOTORS.NS", "Tata Motors Ltd", "Auto", 752.0),
    ("WIPRO.NS", "Wipro Ltd", "IT Services", 405.0),
    ("HCLTECH.NS", "HCL Technologies Ltd", "IT Services", 1200.0),
    ("ULTRACEMCO.NS", "UltraTech Cement Ltd", "Cement", 8500.0),
    ("TITAN.NS", "Titan Company Ltd", "Consumer", 3200.0),
    ("ASIANPAINT.NS", "Asian Paints Ltd", "Consumer", 3000.0),
    ("NESTLEIND.NS", "Nestle India Ltd", "FMCG", 22000.0),
    ("DRREDDY.NS", "Dr. Reddy's Laboratories", "Pharma", 5200.0),
    ("TATASTEEL.NS", "Tata Steel Ltd", "Metals", 135.0),
    ("NTPC.NS", "NTPC Ltd", "Power", 200.0),
    ("ONGC.NS", "Oil & Natural Gas Corp", "Oil & Gas", 180.0),
    ("BAJAJFINSV.NS", "Bajaj Finserv Ltd", "NBFC", 1500.0),
    ("LT.NS", "Larsen & Toubro Ltd", "Capital Goods", 2200.0),
    ("M&M.NS", "Mahindra & Mahindra Ltd", "Auto", 1400.0),
    ("TECHM.NS", "Tech Mahindra Ltd", "IT Services", 1100.0),
    ("POWERGRID.NS", "Power Grid Corp of India", "Power", 220.0),
    ("COALINDIA.NS", "Coal India Ltd", "Metals", 350.0),
    ("CIPLA.NS", "Cipla Ltd", "Pharma", 1050.0),
    ("BPCL.NS", "Bharat Petroleum Corp", "Oil & Gas", 280.0),
    ("HINDALCO.NS", "Hindalco Industries Ltd", "Metals", 450.0),
    ("JSWSTEEL.NS", "JSW Steel Ltd", "Metals", 720.0),
    ("SHREECEM.NS", "Shree Cement Ltd", "Cement", 24000.0),
    ("ADANIPORTS.NS", "Adani Ports & SEZ Ltd", "Infrastructure", 1250.0),
    ("ADANIENT.NS", "Adani Enterprises Ltd", "Conglomerate", 2900.0),
    ("AXISBANK.NS", "Axis Bank Ltd", "Banking", 1120.0),
    ("INDUSINDBK.NS", "IndusInd Bank Ltd", "Banking", 1400.0),
    ("DIVISLAB.NS", "Divi's Laboratories Ltd", "Pharma", 3800.0),
    ("GRASIM.NS", "Grasim Industries Ltd", "Cement", 2300.0),
    ("HEROMOTOCO.NS", "Hero MotoCorp Ltd", "Auto", 4600.0),
    ("EICHERMOT.NS", "Eicher Motors Ltd", "Auto", 4200.0),
    ("BRITANNIA.NS", "Britannia Industries Ltd", "FMCG", 5100.0),
    ("IOC.NS", "Indian Oil Corporation Ltd", "Oil & Gas", 155.0),
    ("TRENT.NS", "Trent Ltd", "Consumer", 5200.0),
    ("ZOMATO.NS", "Zomato Ltd", "Consumer Tech", 240.0),
    ("HAL.NS", "Hindustan Aeronautics Ltd", "Defence", 4100.0),
    ("BEL.NS", "Bharat Electronics Ltd", "Defence", 285.0),
    ("DLF.NS", "DLF Ltd", "Real Estate", 820.0),
]

SECTORS: dict[str, list[str]] = {}
for _sym, _name, _sec, _px in NIFTY50_STOCKS:
    SECTORS.setdefault(_sec, []).append(_sym)

INDICES: list[tuple[str, str, str, float, bool]] = [
    ("^NSEI", "Nifty 50", "🇮🇳", 23500.0, False),
    ("^BSESN", "Sensex", "📊", 77500.0, False),
    ("^NSEBANK", "Bank Nifty", "🏦", 50200.0, False),
    ("^CNXIT", "Nifty IT", "💻", 39800.0, False),
    ("^INDIAVIX", "India VIX", "⚡", 14.5, False),
    ("^GSPC", "S&P 500", "🇺🇸", 5800.0, True),
    ("^DJI", "Dow Jones", "📈", 42500.0, True),
    ("^IXIC", "NASDAQ", "💻", 18500.0, True),
]

RSS_FEEDS: list[tuple[str, str]] = [
    ("Economic Times", "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms"),
    ("Moneycontrol", "https://www.moneycontrol.com/rss/marketreports.xml"),
    ("LiveMint Markets", "https://www.livemint.com/rss/markets"),
]

DEFAULT_SETTINGS: dict[str, object] = {
    "dark_mode": True,
    "notifications": True,
    "sound": True,
    "update_interval": 30,
    "telegram_bot_token": "",
    "telegram_chat_id": "",
    "webhook_url": "",
}


def normalize_symbol(sym: str, exchange: str = "NSE") -> str:
    """Normalize an Indian equity or index symbol to Yahoo Finance format (.NS / .BO / ^)."""
    s = (sym or "").upper().strip()
    if not s:
        return ""
    if s.startswith("^") or "." in s:
        return s
    suffix = ".BO" if exchange.upper().strip() == "BSE" else ".NS"
    return f"{s}{suffix}"


def is_indian_market_open() -> bool:
    """Return True during NSE/BSE regular trading hours (Mon-Fri, 09:15-15:30 IST)."""
    from datetime import datetime, timedelta, timezone

    ist = timezone(timedelta(hours=5, minutes=30))
    now = datetime.now(ist)
    if now.weekday() >= 5:
        return False
    mins = now.hour * 60 + now.minute
    return 9 * 60 + 15 <= mins <= 15 * 60 + 30


def get_base_price(sym: str) -> float:
    """Return a realistic reference price for offline fallback."""
    norm = normalize_symbol(sym)
    for s, _n, _sec, px in NIFTY50_STOCKS:
        if s == norm:
            return px
    for s, _n, _ic, px, _g in INDICES:
        if s == norm:
            return px
    return float(500 + abs(hash(norm)) % 3000)


def get_symbol_meta(sym: str) -> tuple[str, str]:
    """Return (company_name, sector) for a symbol if known."""
    norm = normalize_symbol(sym)
    for s, name, sec, _px in NIFTY50_STOCKS:
        if s == norm:
            return name, sec
    for s, name, _ic, _px, _g in INDICES:
        if s == norm:
            return name, "Index"
    return norm.replace(".NS", "").replace(".BO", ""), "Equity"
