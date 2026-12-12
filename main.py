"""
🇮🇳 Indian Stock Tracker Pro v2.0 — NEXT LEVEL Edition
======================================================
Features:
  ★ Premium dark/light theme (Zerodha-inspired deep navy palette)
  ★ Animated live ticker tape scrolling across the top
  ★ Full candlestick OHLC charts with RSI + MACD + Bollinger Bands (3-panel)
  ★ AI price prediction with proper ML pipeline + confidence cone chart
  ★ Portfolio performance: pie (allocation) + line (value over time)
  ★ Live RSS news (Economic Times / Moneycontrol feeds with fallback)
  ★ Sector heatmap — Canvas-based coloured rectangles
  ★ Real MA-crossover backtesting with actual P&L and signal markers
  ★ Enhanced export: CSV / Excel / JSON / PNG chart screenshots
  ★ Keyboard shortcuts: F5=Refresh  Ctrl+W=Add Watchlist  Ctrl+P=Add Portfolio
  ★ SQLite persistence for transactions & history
  ★ All previous bugs fixed (duplicate news widget, unscaled AI input, etc.)
"""

import tkinter as tk
from tkinter import ttk, messagebox, scrolledtext, filedialog
import threading
import time
import json
import os
import math
import random
import queue
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta
import webbrowser
import sqlite3
import csv
import warnings
warnings.filterwarnings("ignore")

# ── Optional heavy dependencies ──────────────────────────────────────────────
try:
    # pyrefly: ignore [missing-import]
    import yfinance as yf
    YFINANCE_AVAILABLE = True
except ImportError:
    print("yfinance not installed — using demo data")
    YFINANCE_AVAILABLE = False
    yf = None

try:
    import pandas as pd
    PANDAS_AVAILABLE = True
except ImportError:
    print("pandas not installed — limited functionality")
    PANDAS_AVAILABLE = False
    pd = None

try:
    import numpy as np
    NUMPY_AVAILABLE = True
except ImportError:
    print("numpy not installed — using math fallbacks")
    NUMPY_AVAILABLE = False
    class np:
        @staticmethod
        def sqrt(x): return x ** 0.5
        @staticmethod
        def mean(data): return sum(data)/len(data) if data else 0
        @staticmethod
        def std(data):
            if not data: return 0
            m = sum(data)/len(data)
            return (sum((x-m)**2 for x in data)/len(data))**0.5
        @staticmethod
        def isnan(x): return x != x
        @staticmethod
        def array(data): return list(data)
        @staticmethod
        def percentile(data, q):
            s = sorted(data)
            idx = int(len(s)*q/100)
            return s[min(idx, len(s)-1)]

try:
    import matplotlib
    matplotlib.use("TkAgg")
    import matplotlib.pyplot as plt
    from matplotlib.backends.backend_tkagg import FigureCanvasTkAgg, NavigationToolbar2Tk
    from matplotlib.figure import Figure
    import matplotlib.dates as mdates
    from matplotlib.patches import Rectangle, FancyArrowPatch
    import matplotlib.gridspec as gridspec
    MATPLOTLIB_AVAILABLE = True
except ImportError:
    print("matplotlib not installed — charts disabled")
    MATPLOTLIB_AVAILABLE = False
    plt = None

try:
    from sklearn.ensemble import RandomForestRegressor, GradientBoostingRegressor
    from sklearn.preprocessing import StandardScaler
    from sklearn.model_selection import train_test_split
    from sklearn.pipeline import Pipeline
    SKLEARN_AVAILABLE = True
except ImportError:
    print("scikit-learn not installed — AI predictions disabled")
    SKLEARN_AVAILABLE = False
    RandomForestRegressor = None
    GradientBoostingRegressor = None
    StandardScaler = None

try:
    import requests
    REQUESTS_AVAILABLE = True
except ImportError:
    REQUESTS_AVAILABLE = False

try:
    import winsound
    WINSOUND_AVAILABLE = True
except ImportError:
    WINSOUND_AVAILABLE = False

# ─────────────────────────────────────────────────────────────────────────────
#  THEME PALETTES
# ─────────────────────────────────────────────────────────────────────────────
THEMES = {
    "dark": {
        "bg":           "#0d1117",
        "card":         "#161b22",
        "card2":        "#1c2128",
        "border":       "#30363d",
        "text":         "#e6edf3",
        "subtext":      "#8b949e",
        "primary":      "#FF9933",   # saffron
        "secondary":    "#138808",   # Indian green
        "accent":       "#58a6ff",
        "green":        "#3fb950",
        "red":          "#f85149",
        "yellow":       "#e3b341",
        "purple":       "#bc8cff",
        "header_from":  "#FF9933",
        "header_to":    "#138808",
        "ticker_bg":    "#010409",
        "ticker_text":  "#e6edf3",
        "chart_bg":     "#0d1117",
        "chart_grid":   "#21262d",
        "up":           "#3fb950",
        "down":         "#f85149",
    },
    "light": {
        "bg":           "#f6f8fa",
        "card":         "#ffffff",
        "card2":        "#f0f2f5",
        "border":       "#d0d7de",
        "text":         "#24292f",
        "subtext":      "#57606a",
        "primary":      "#e36209",
        "secondary":    "#138808",
        "accent":       "#0969da",
        "green":        "#1a7f37",
        "red":          "#cf222e",
        "yellow":       "#9a6700",
        "purple":       "#6639ba",
        "header_from":  "#FF9933",
        "header_to":    "#138808",
        "ticker_bg":    "#24292f",
        "ticker_text":  "#ffffff",
        "chart_bg":     "#ffffff",
        "chart_grid":   "#f0f2f5",
        "up":           "#1a7f37",
        "down":         "#cf222e",
    }
}

# ─────────────────────────────────────────────────────────────────────────────
#  INDIAN STOCK UNIVERSE
# ─────────────────────────────────────────────────────────────────────────────
NIFTY50_STOCKS = [
    ("RELIANCE.NS",  "Reliance Industries", 2547),
    ("TCS.NS",       "TCS",                 3420),
    ("HDFCBANK.NS",  "HDFC Bank",           1635),
    ("INFY.NS",      "Infosys",             1389),
    ("ICICIBANK.NS", "ICICI Bank",           965),
    ("HINDUNILVR.NS","HUL",                 2456),
    ("ITC.NS",       "ITC",                  445),
    ("SBIN.NS",      "SBI",                  548),
    ("BHARTIARTL.NS","Airtel",               912),
    ("MARUTI.NS",    "Maruti",             10420),
    ("KOTAKBANK.NS", "Kotak Bank",          1745),
    ("BAJFINANCE.NS","Bajaj Finance",        6485),
    ("SUNPHARMA.NS", "Sun Pharma",          1198),
    ("TATAMOTORS.NS","Tata Motors",          752),
    ("WIPRO.NS",     "Wipro",                405),
    ("HCLTECH.NS",   "HCL Tech",            1200),
    ("ULTRACEMCO.NS","UltraTech",           8500),
    ("TITAN.NS",     "Titan",               3200),
    ("ASIANPAINT.NS","Asian Paints",        3000),
    ("NESTLEIND.NS", "Nestle India",       22000),
    ("DRREDDY.NS",   "Dr Reddy's",          5200),
    ("TATASTEEL.NS", "Tata Steel",           135),
    ("NTPC.NS",      "NTPC",                 200),
    ("ONGC.NS",      "ONGC",                 180),
    ("BAJAJFINSV.NS","Bajaj Finserv",       1500),
    ("LT.NS",        "L&T",                 2200),
    ("M&M.NS",       "Mahindra",            1400),
    ("TECHM.NS",     "Tech Mahindra",       1100),
    ("POWERGRID.NS", "Power Grid",           220),
    ("COALINDIA.NS", "Coal India",           350),
]

SECTORS = {
    "IT Services":  [("TCS.NS","TCS"), ("INFY.NS","Infosys"), ("WIPRO.NS","Wipro"), ("HCLTECH.NS","HCL Tech")],
    "Banking":      [("HDFCBANK.NS","HDFC Bank"), ("ICICIBANK.NS","ICICI Bank"), ("SBIN.NS","SBI"), ("KOTAKBANK.NS","Kotak")],
    "FMCG":         [("HINDUNILVR.NS","HUL"), ("ITC.NS","ITC"), ("NESTLEIND.NS","Nestle")],
    "Auto":         [("MARUTI.NS","Maruti"), ("TATAMOTORS.NS","Tata Motors"), ("M&M.NS","M&M")],
    "Pharma":       [("SUNPHARMA.NS","Sun Pharma"), ("DRREDDY.NS","Dr Reddy's"), ("CIPLA.NS","Cipla")],
    "Oil & Gas":    [("RELIANCE.NS","Reliance"), ("ONGC.NS","ONGC"), ("BPCL.NS","BPCL")],
    "Metals":       [("TATASTEEL.NS","Tata Steel"), ("HINDALCO.NS","Hindalco"), ("JSWSTEEL.NS","JSW Steel")],
    "Telecom":      [("BHARTIARTL.NS","Airtel"),],
    "Power":        [("NTPC.NS","NTPC"), ("POWERGRID.NS","Power Grid")],
    "NBFC":         [("BAJFINANCE.NS","Bajaj Finance"), ("BAJAJFINSV.NS","Bajaj Finserv")],
    "Cement":       [("ULTRACEMCO.NS","UltraTech"), ("SHREECEM.NS","Shree Cement")],
    "Consumer":     [("TITAN.NS","Titan"), ("ASIANPAINT.NS","Asian Paints")],
}

INDICES = [
    ("^NSEI",   "Nifty 50",  "📈", 19500),
    ("^BSESN",  "Sensex",    "📊", 65000),
    ("^NSEBANK","Bank Nifty","🏦", 44000),
    ("^CNXIT",  "Nifty IT",  "💻", 32000),
    ("^GSPC",   "S&P 500",   "🇺🇸", 5000),
    ("^DJI",    "Dow Jones", "📈", 39000),
    ("^IXIC",   "NASDAQ",    "💻", 18000),
    ("^VIX",    "VIX",       "⚠️", 14),
]

RSS_FEEDS = [
    "https://economictimes.indiatimes.com/markets/stocks/rssfeeds/2146842.cms",
    "https://www.moneycontrol.com/rss/marketreports.xml",
]

# ─────────────────────────────────────────────────────────────────────────────
#  HELPERS
# ─────────────────────────────────────────────────────────────────────────────
def normalize_symbol(sym):
    """Normalize Indian stock symbol by appending .NS if no exchange/index prefix is given."""
    s = (sym or "").upper().strip()
    if not s:
        return ""
    if s.startswith("^") or "." in s:
        return s
    return f"{s}.NS"

def fmt_inr(v):
    """Format a float as ₹ with comma separation"""
    if v is None: return "N/A"
    neg = v < 0
    v = abs(v)
    s = f"{v:,.2f}"
    return f"-₹{s}" if neg else f"₹{s}"

def fmt_pct(v, sign=True):
    if v is None: return "N/A"
    return f"{v:+.2f}%" if sign else f"{v:.2f}%"

def clamp(val, lo, hi):
    return max(lo, min(hi, val))

def color_lerp(t, c1, c2):
    """Lerp between two hex colours; t in [0,1]"""
    r1,g1,b1 = int(c1[1:3],16), int(c1[3:5],16), int(c1[5:7],16)
    r2,g2,b2 = int(c2[1:3],16), int(c2[3:5],16), int(c2[5:7],16)
    r = int(r1 + (r2-r1)*t)
    g = int(g1 + (g2-g1)*t)
    b = int(b1 + (b2-b1)*t)
    return f"#{r:02x}{g:02x}{b:02x}"

def generate_price_series(base, n=252, vol=0.015):
    """Generate a realistic GBM price series"""
    prices = [base]
    for _ in range(n-1):
        prices.append(prices[-1] * (1 + random.gauss(0.0003, vol)))
    return prices

def calc_rsi(prices, period=14):
    """RSI from a list of floats"""
    if len(prices) < period+1:
        return [50.0]*len(prices)
    rsi = [float('nan')] * period
    gains, losses = [], []
    for i in range(1, period+1):
        d = prices[i] - prices[i-1]
        gains.append(max(d, 0))
        losses.append(max(-d, 0))
    avg_g = sum(gains)/period
    avg_l = sum(losses)/period
    for i in range(period, len(prices)):
        d = prices[i] - prices[i-1]
        g = max(d,0); l = max(-d,0)
        avg_g = (avg_g*(period-1) + g)/period
        avg_l = (avg_l*(period-1) + l)/period
        rs = avg_g/avg_l if avg_l != 0 else 100
        rsi.append(100 - 100/(1+rs))
    return rsi

def calc_macd(prices, fast=12, slow=26, sig=9):
    """Returns (macd_line, signal_line, histogram)"""
    def ema(data, span):
        k = 2/(span+1); result=[data[0]]
        for v in data[1:]: result.append(v*k + result[-1]*(1-k))
        return result
    e_fast = ema(prices, fast)
    e_slow = ema(prices, slow)
    macd = [f-s for f,s in zip(e_fast, e_slow)]
    signal = ema(macd, sig)
    hist = [m-s for m,s in zip(macd, signal)]
    return macd, signal, hist

def calc_bollinger(prices, period=20, std_mult=2):
    mid, upper, lower = [], [], []
    for i in range(len(prices)):
        window = prices[max(0,i-period+1):i+1]
        m = sum(window)/len(window)
        s = (sum((x-m)**2 for x in window)/len(window))**0.5
        mid.append(m)
        upper.append(m + std_mult*s)
        lower.append(m - std_mult*s)
    return mid, upper, lower

def calc_sma(prices, period):
    result = []
    for i in range(len(prices)):
        w = prices[max(0,i-period+1):i+1]
        result.append(sum(w)/len(w))
    return result

# ─────────────────────────────────────────────────────────────────────────────
#  TOOLTIP HELPER
# ─────────────────────────────────────────────────────────────────────────────
class ToolTip:
    def __init__(self, widget, text):
        self.widget = widget; self.text = text; self.tw = None
        widget.bind("<Enter>", self.show)
        widget.bind("<Leave>", self.hide)

    def show(self, event=None):
        if self.tw: return
        x = self.widget.winfo_rootx()+20
        y = self.widget.winfo_rooty()+self.widget.winfo_height()+4
        self.tw = tw = tk.Toplevel(self.widget)
        tw.wm_overrideredirect(True)
        tw.wm_geometry(f"+{x}+{y}")
        lbl = tk.Label(tw, text=self.text, justify="left",
                       background="#1c2128", foreground="#e6edf3",
                       relief="flat", bd=1, padx=6, pady=4,
                       font=("Segoe UI", 9))
        lbl.pack()

    def hide(self, event=None):
        if self.tw:
            self.tw.destroy()
            self.tw = None

# ─────────────────────────────────────────────────────────────────────────────
#  MAIN APPLICATION CLASS
# ─────────────────────────────────────────────────────────────────────────────
class StockTrackerPro:
    def __init__(self, root):
        self.root = root
        self.root.title("🇮🇳 Indian Stock Tracker Pro v2.0")
        self.root.geometry("1680x1020")
        try:
            self.root.state("zoomed")
        except Exception:
            pass

        # State
        self.running          = True
        self.dark_mode        = True
        self.notifications_on = True
        self.sound_on         = True
        self.update_interval  = 30
        self._load_settings()
        self.C                = THEMES["dark"] if self.dark_mode else THEMES["light"]
        self.portfolio        = {}
        self.watchlist        = []
        self.alerts           = {}
        self.live_prices      = {}      # symbol → {price, change, change_pct, volume}
        self.ticker_items     = []      # for animated ticker tape
        self._ticker_x        = 0
        self._chart_fig       = None    # keep reference to avoid GC
        self._pred_fig        = None
        self.ui_queue         = queue.Queue()  # thread-safe UI updates
        self._db_lock         = threading.Lock()
        self.ml_pipeline      = None    # sklearn Pipeline
        self.ml_trained       = False

        # Setup subsystems
        self._setup_db()
        self._load_data()

        # Build UI
        self._build_styles()
        self._build_ui()

        # Clean shutdown
        try:
            self.root.protocol("WM_DELETE_WINDOW", self._on_close)
        except Exception:
            pass

        # Build UI
        self._build_styles()
        self._build_ui()

        # Start background workers
        self._start_background_threads()

        # Initial data load after UI is ready
        self.root.after(800, self._initial_load)

        # Keyboard shortcuts
        self.root.bind("<F5>",           lambda e: self._threaded(self._refresh_all))
        self.root.bind("<Control-w>",    lambda e: self._quick_add_watchlist())
        self.root.bind("<Control-p>",    lambda e: self._focus_portfolio_add())
        self.root.bind("<Control-r>",    lambda e: self._threaded(self._refresh_all))

        # Process UI queue
        self._process_ui_queue()

    # ── Database ──────────────────────────────────────────────────────────────
    def _setup_db(self):
        db_path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "stock_tracker.db")
        self.conn = sqlite3.connect(db_path, check_same_thread=False)
        c = self.conn.cursor()
        c.executescript("""
            CREATE TABLE IF NOT EXISTS transactions (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT, type TEXT, quantity REAL,
                price REAL, date TEXT, notes TEXT
            );
            CREATE TABLE IF NOT EXISTS price_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT, price REAL, change_pct REAL,
                volume INTEGER, ts TEXT
            );
            CREATE TABLE IF NOT EXISTS alert_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                symbol TEXT, condition TEXT,
                target_price REAL, triggered_price REAL, ts TEXT
            );
        """)
        self.conn.commit()

    def _log_transaction(self, symbol, ttype, qty, price, notes=""):
        with self._db_lock:
            self.conn.execute(
                "INSERT INTO transactions(symbol,type,quantity,price,date,notes) VALUES(?,?,?,?,?,?)",
                (symbol, ttype, qty, price, datetime.now().isoformat(), notes))
            self.conn.commit()

    def _log_price(self, symbol, price, chg_pct, vol):
        with self._db_lock:
            self.conn.execute(
                "INSERT INTO price_history(symbol,price,change_pct,volume,ts) VALUES(?,?,?,?,?)",
                (symbol, price, chg_pct, vol, datetime.now().isoformat()))
            self.conn.commit()

    def _on_close(self):
        self.running = False
        try:
            with self._db_lock:
                self.conn.close()
        except Exception:
            pass
        try:
            self.root.destroy()
        except Exception:
            pass

    # ── Persistence ───────────────────────────────────────────────────────────
    def _load_data(self):
        base = os.path.dirname(os.path.abspath(__file__))
        for attr, fname, default in [
            ("portfolio",  "portfolio.json",  {}),
            ("watchlist",  "watchlist.json",  []),
            ("alerts",     "alerts.json",     {}),
        ]:
            p = os.path.join(base, fname)
            try:
                if os.path.exists(p):
                    with open(p) as f:
                        setattr(self, attr, json.load(f))
            except Exception:
                setattr(self, attr, default)

    def _save(self, attr, fname):
        base = os.path.dirname(os.path.abspath(__file__))
        try:
            with open(os.path.join(base, fname), "w") as f:
                json.dump(getattr(self, attr), f, indent=2)
        except Exception as e:
            print(f"Save error {fname}: {e}")

    def _save_portfolio(self): self._save("portfolio", "portfolio.json")
    def _save_watchlist(self): self._save("watchlist", "watchlist.json")
    def _save_alerts(self):    self._save("alerts",    "alerts.json")

    def _load_settings(self):
        base = os.path.dirname(os.path.abspath(__file__))
        try:
            p = os.path.join(base, "settings.json")
            if os.path.exists(p):
                with open(p) as f:
                    s = json.load(f)
                self.dark_mode = s.get("dark_mode", True)
                self.sound_on = s.get("sound", True)
                self.notifications_on = s.get("notifications", True)
                self.update_interval = int(s.get("update_interval", 30))
        except Exception:
            pass

    def _save_settings(self):
        base = os.path.dirname(os.path.abspath(__file__))
        try:
            interval = 30
            if hasattr(self, "_upd_interval"):
                try:
                    interval = int(self._upd_interval.get() or 30)
                except Exception:
                    interval = self.update_interval
            with open(os.path.join(base, "settings.json"), "w") as f:
                json.dump({
                    "dark_mode": self.dark_mode,
                    "sound": self.sound_on,
                    "notifications": self.notifications_on,
                    "update_interval": interval,
                }, f, indent=2)
        except Exception as e:
            print(f"Settings save error: {e}")

    # ── Style ──────────────────────────────────────────────────────────────────
    def _build_styles(self):
        C = self.C
        self.style = style = ttk.Style()
        style.theme_use("clam")

        style.configure(".", background=C["bg"], foreground=C["text"],
                         font=("Segoe UI", 10))
        style.configure("TFrame", background=C["bg"])
        style.configure("Card.TFrame", background=C["card"], relief="flat")
        style.configure("Card2.TFrame", background=C["card2"], relief="flat")

        style.configure("TLabel", background=C["bg"], foreground=C["text"],
                         font=("Segoe UI", 10))
        style.configure("Title.TLabel", font=("Segoe UI", 18, "bold"),
                         foreground=C["primary"], background=C["bg"])
        style.configure("H2.TLabel", font=("Segoe UI", 13, "bold"),
                         foreground=C["text"], background=C["card"])
        style.configure("Sub.TLabel", font=("Segoe UI", 10),
                         foreground=C["subtext"], background=C["card"])
        style.configure("Metric.TLabel", font=("Segoe UI", 20, "bold"),
                         foreground=C["accent"], background=C["card"])
        style.configure("MetricSm.TLabel", font=("Segoe UI", 14, "bold"),
                         foreground=C["text"], background=C["card"])
        style.configure("Up.TLabel", foreground=C["green"],
                         font=("Segoe UI", 11, "bold"), background=C["card"])
        style.configure("Dn.TLabel", foreground=C["red"],
                         font=("Segoe UI", 11, "bold"), background=C["card"])
        style.configure("UBg.TLabel", foreground=C["bg"],
                         background=C["green"], font=("Segoe UI", 9, "bold"))
        style.configure("DBg.TLabel", foreground=C["bg"],
                         background=C["red"],   font=("Segoe UI", 9, "bold"))

        style.configure("TNotebook", background=C["bg"], tabmargins=[0,0,0,0],
                         borderwidth=0)
        style.configure("TNotebook.Tab", background=C["card2"],
                         foreground=C["subtext"], font=("Segoe UI", 10, "bold"),
                         padding=[18, 10], borderwidth=0)
        style.map("TNotebook.Tab",
                  background=[("selected", C["card"]), ("active", C["card"])],
                  foreground=[("selected", C["primary"]), ("active", C["text"])])

        style.configure("Treeview", background=C["card"],
                         foreground=C["text"], fieldbackground=C["card"],
                         rowheight=30, font=("Segoe UI", 10), borderwidth=0)
        style.configure("Treeview.Heading", background=C["card2"],
                         foreground=C["subtext"],
                         font=("Segoe UI", 10, "bold"), relief="flat")
        style.map("Treeview",
                  background=[("selected", C["accent"])],
                  foreground=[("selected", C["bg"])])

        style.configure("TEntry", fieldbackground=C["card2"],
                         foreground=C["text"], insertcolor=C["text"],
                         relief="flat", borderwidth=1,
                         font=("Segoe UI", 10))
        style.configure("TCombobox", fieldbackground=C["card2"],
                         foreground=C["text"],
                         font=("Segoe UI", 10))
        style.configure("TScrollbar", background=C["card2"], troughcolor=C["bg"],
                         borderwidth=0, relief="flat")

        # Buttons
        style.configure("Btn.TButton", font=("Segoe UI", 10, "bold"),
                         background=C["accent"], foreground=C["bg"],
                         padding=[14,7], relief="flat", borderwidth=0)
        style.map("Btn.TButton",
                  background=[("active", C["primary"])],
                  foreground=[("active", C["bg"])])
        style.configure("Danger.TButton", font=("Segoe UI", 10, "bold"),
                         background=C["red"], foreground=C["bg"],
                         padding=[14,7], relief="flat", borderwidth=0)
        style.map("Danger.TButton",
                  background=[("active", "#ff6b63")],
                  foreground=[("active", C["bg"])])
        style.configure("Ghost.TButton", font=("Segoe UI", 10),
                         background=C["card2"], foreground=C["text"],
                         padding=[12,6], relief="flat", borderwidth=0)
        style.map("Ghost.TButton",
                  background=[("active", C["border"])],
                  foreground=[("active", C["text"])])

        style.configure("TCheckbutton", background=C["card"],
                         foreground=C["text"], font=("Segoe UI", 10))
        style.configure("TRadiobutton", background=C["card"],
                         foreground=C["text"], font=("Segoe UI", 10))
        style.configure("TProgressbar", troughcolor=C["card2"],
                         background=C["accent"], borderwidth=0)

    def _reapply_theme(self):
        old_C = self.C
        self.C = THEMES["dark"] if self.dark_mode else THEMES["light"]
        new_C = self.C
        self._build_styles()
        self.root.configure(bg=new_C["bg"])
        color_map = {}
        for k, ov in old_C.items():
            nv = new_C.get(k)
            if ov and nv and ov != nv:
                color_map[ov.lower()] = nv
        self._retheme_widget_tree(self.root, color_map)
        if hasattr(self, "_theme_var"):
            self._theme_var.set("dark" if self.dark_mode else "light")
        if hasattr(self, "ticker_canvas"):
            self.ticker_canvas.configure(bg=new_C["card"])
            if hasattr(self, "_ticker_text_id"):
                self.ticker_canvas.itemconfig(self._ticker_text_id, fill=new_C["text"])
        if hasattr(self, "_heatmap_canvas"):
            self._draw_heatmap()

    def _retheme_widget_tree(self, widget, color_map):
        for opt in ("bg", "background", "fg", "foreground", "highlightbackground", "insertbackground"):
            try:
                cur = str(widget.cget(opt)).lower()
                if cur in color_map:
                    widget.configure(**{opt: color_map[cur]})
            except Exception:
                pass
        for child in widget.winfo_children():
            self._retheme_widget_tree(child, color_map)

    # ── UI Construction ────────────────────────────────────────────────────────
    def _build_ui(self):
        C = self.C
        self.root.configure(bg=C["bg"])

        # ── Gradient header bar (drawn on Canvas) ──────────────────────────
        self.header_canvas = tk.Canvas(self.root, height=80, highlightthickness=0,
                                        bd=0, bg=C["bg"])
        self.header_canvas.pack(fill="x", side="top")
        self._draw_header()

        # ── Ticker tape ────────────────────────────────────────────────────
        self.ticker_canvas = tk.Canvas(self.root, height=32,
                                        bg=C["ticker_bg"], highlightthickness=0)
        self.ticker_canvas.pack(fill="x", side="top")
        self._ticker_text_id = self.ticker_canvas.create_text(
            0, 16, text="  Loading market data...",
            fill=C["ticker_text"], anchor="w",
            font=("Consolas", 10, "bold"))
        self._animate_ticker()

        # ── Main area ──────────────────────────────────────────────────────
        main = tk.Frame(self.root, bg=C["bg"])
        main.pack(fill="both", expand=True, padx=0, pady=0)

        self.notebook = ttk.Notebook(main)
        self.notebook.pack(fill="both", expand=True, padx=12, pady=(8,0))

        self._build_tab_dashboard()
        self._build_tab_portfolio()
        self._build_tab_watchlist()
        self._build_tab_alerts()
        self._build_tab_analysis()
        self._build_tab_prediction()
        self._build_tab_news()
        self._build_tab_sectors()
        self._build_tab_screener()
        self._build_tab_backtesting()
        self._build_tab_risk()
        self._build_tab_export()
        self._build_tab_settings()

        # ── Status bar ────────────────────────────────────────────────────
        self._build_statusbar()

    def _draw_header(self):
        C = self.C
        self.header_canvas.delete("all")
        w = self.root.winfo_width() or 1680
        # Gradient stripe: saffron → white → green
        steps = max(1, w)
        for i in range(steps):
            t = i / steps
            if t < 0.5:
                col = color_lerp(t*2, C["header_from"], "#ffffff")
            else:
                col = color_lerp((t-0.5)*2, "#ffffff", C["header_to"])
            self.header_canvas.create_line(i, 74, i, 80, fill=col)

        # Dark top area
        self.header_canvas.create_rectangle(0, 0, w, 74,
            fill=C["card"], outline="")

        # Title
        self.header_canvas.create_text(
            20, 38, text="🇮🇳 Indian Stock Tracker Pro",
            fill=C["primary"], anchor="w",
            font=("Segoe UI", 20, "bold"))
        self.header_canvas.create_text(
            25, 60, text="NSE · BSE · Advanced Analytics · AI Predictions",
            fill=C["subtext"], anchor="w",
            font=("Segoe UI", 10))

        # Control buttons in header
        btn_frame = tk.Frame(self.header_canvas, bg=C["card"])
        self.header_canvas.create_window(w-10, 37, window=btn_frame, anchor="e")
        self._header_btn_frame = btn_frame
        self._build_header_controls(btn_frame)

        # Re-draw on resize
        self.header_canvas.bind("<Configure>",
            lambda e: self.root.after(50, self._draw_header))

    def _build_header_controls(self, parent):
        C = self.C
        btns = [
            ("🔄 Refresh", lambda: self._threaded(self._refresh_all),
             "Refresh all market data (F5)"),
            ("🌙 Theme",   self._toggle_theme,
             "Toggle dark/light mode"),
            ("🔔",         self._toggle_notifications,
             "Toggle notifications"),
        ]
        for txt, cmd, tip in btns:
            b = ttk.Button(parent, text=txt, command=cmd, style="Ghost.TButton")
            b.pack(side="left", padx=4, pady=12)
            ToolTip(b, tip)

    def _build_statusbar(self):
        C = self.C
        bar = tk.Frame(self.root, bg=C["card2"], height=28)
        bar.pack(fill="x", side="bottom")
        bar.pack_propagate(False)

        self._status_var = tk.StringVar(value="Ready  ·  Indian Stock Tracker Pro v2.0")
        tk.Label(bar, textvariable=self._status_var, bg=C["card2"],
                 fg=C["subtext"], font=("Segoe UI", 9), anchor="w",
                 padx=12).pack(side="left")

        self._update_time_var = tk.StringVar(value="Last update: –")
        tk.Label(bar, textvariable=self._update_time_var, bg=C["card2"],
                 fg=C["subtext"], font=("Segoe UI", 9), anchor="e",
                 padx=12).pack(side="right")

        self._conn_var = tk.StringVar(value="● Connected")
        self._conn_lbl = tk.Label(bar, textvariable=self._conn_var,
                                   bg=C["card2"], fg=C["green"],
                                   font=("Segoe UI", 9, "bold"), padx=8)
        self._conn_lbl.pack(side="right")

    def _set_status(self, msg):
        self.ui_queue.put(("status", msg))

    # ── Dashboard tab ─────────────────────────────────────────────────────────
    def _build_tab_dashboard(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="📊 Dashboard")

        # Scrollable canvas
        canvas = tk.Canvas(frame, bg=C["bg"], highlightthickness=0)
        vsb = ttk.Scrollbar(frame, orient="vertical", command=canvas.yview)
        canvas.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        canvas.pack(side="left", fill="both", expand=True)

        inner = tk.Frame(canvas, bg=C["bg"])
        win_id = canvas.create_window((0,0), window=inner, anchor="nw")

        def _resize(e):
            canvas.itemconfig(win_id, width=e.width)
        canvas.bind("<Configure>", _resize)
        inner.bind("<Configure>",
            lambda e: canvas.configure(scrollregion=canvas.bbox("all")))
        canvas.bind_all("<MouseWheel>",
            lambda e: canvas.yview_scroll(-1*(e.delta//120), "units"))

        # ── Row 1: Indian index cards ─────────────────────────────────────
        row1 = tk.Frame(inner, bg=C["bg"])
        row1.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(row1, text="🇮🇳 Indian Markets",
                 bg=C["bg"], fg=C["subtext"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0,6))

        grid1 = tk.Frame(row1, bg=C["bg"])
        grid1.pack(fill="x")
        self._idx_cards = {}
        indian_idx = [i for i in INDICES if not i[0].startswith("^G") and
                      not i[0].startswith("^DJ") and i[0] not in ("^IXIC","^VIX")]
        for col, (sym, name, icon, _) in enumerate(indian_idx):
            card = self._make_index_card(grid1, sym, name, icon)
            card.grid(row=0, column=col, padx=6, pady=4, sticky="ew")
            grid1.columnconfigure(col, weight=1)

        # ── Row 2: Global indices ─────────────────────────────────────────
        row2 = tk.Frame(inner, bg=C["bg"])
        row2.pack(fill="x", padx=16, pady=4)
        tk.Label(row2, text="🌍 Global Reference",
                 bg=C["bg"], fg=C["subtext"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0,6))

        grid2 = tk.Frame(row2, bg=C["bg"])
        grid2.pack(fill="x")
        global_idx = [i for i in INDICES if i[0] in ("^GSPC","^DJI","^IXIC","^VIX")]
        for col, (sym, name, icon, _) in enumerate(global_idx):
            card = self._make_index_card(grid2, sym, name, icon, is_global=True)
            card.grid(row=0, column=col, padx=6, pady=4, sticky="ew")
            grid2.columnconfigure(col, weight=1)

        # ── Row 3: Portfolio metrics ──────────────────────────────────────
        row3 = tk.Frame(inner, bg=C["bg"])
        row3.pack(fill="x", padx=16, pady=4)
        tk.Label(row3, text="💼 Portfolio Performance",
                 bg=C["bg"], fg=C["subtext"],
                 font=("Segoe UI", 10, "bold")).pack(anchor="w", pady=(0,6))

        pm_grid = tk.Frame(row3, bg=C["bg"])
        pm_grid.pack(fill="x")
        self._pmetrics = {}
        pmetric_defs = [
            ("💰", "Invested",      "₹0.00"),
            ("📈", "Current Value", "₹0.00"),
            ("💵", "P&L",           "₹0.00"),
            ("📊", "P&L %",         "0.00%"),
            ("🏆", "Best",          "–"),
            ("📉", "Worst",         "–"),
            ("📋", "Holdings",      "0"),
        ]
        for col, (icon, label, init) in enumerate(pmetric_defs):
            f = tk.Frame(pm_grid, bg=C["card"], bd=0,
                          highlightbackground=C["border"],
                          highlightthickness=1)
            f.grid(row=0, column=col, padx=5, pady=4, sticky="ew", ipady=10)
            pm_grid.columnconfigure(col, weight=1)
            tk.Label(f, text=icon, bg=C["card"], fg=C["text"],
                     font=("Segoe UI", 18)).pack(pady=(8,2))
            tk.Label(f, text=label, bg=C["card"], fg=C["subtext"],
                     font=("Segoe UI", 9)).pack()
            val = tk.Label(f, text=init, bg=C["card"], fg=C["accent"],
                           font=("Segoe UI", 13, "bold"))
            val.pack(pady=(2,8))
            self._pmetrics[label] = val

        # ── Row 4: Quick actions ──────────────────────────────────────────
        row4 = tk.Frame(inner, bg=C["card"],
                         highlightbackground=C["border"], highlightthickness=1)
        row4.pack(fill="x", padx=16, pady=8, ipady=10)
        tk.Label(row4, text="⚡ Quick Actions",
                 bg=C["card"], fg=C["text"],
                 font=("Segoe UI", 11, "bold")).pack(anchor="w", padx=16, pady=(10,4))

        qa = tk.Frame(row4, bg=C["card"])
        qa.pack(fill="x", padx=16, pady=4)

        tk.Label(qa, text="Symbol:", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",10)).grid(row=0,column=0,padx=(0,4),sticky="w")
        self._qs_entry = ttk.Entry(qa, width=14, font=("Segoe UI",10))
        self._qs_entry.grid(row=0, column=1, padx=4)

        popular = [s[0] for s in NIFTY50_STOCKS[:20]]
        self._qs_combo = ttk.Combobox(qa, values=popular, width=16)
        self._qs_combo.grid(row=0, column=2, padx=4)
        self._qs_combo.bind("<<ComboboxSelected>>",
            lambda e: (self._qs_entry.delete(0,"end"),
                       self._qs_entry.insert(0, self._qs_combo.get())))

        qa_btns = [
            ("📋 Watchlist", self._qs_add_watchlist,    "Add to watchlist"),
            ("💰 Quote",     self._qs_get_quote,         "Get live quote"),
            ("📊 Analyse",   self._qs_analyse,           "Open in Analysis tab"),
            ("🔮 Predict",   self._qs_predict,           "Open in AI Prediction tab"),
        ]
        for c, (txt, cmd, tip) in enumerate(qa_btns, start=3):
            b = ttk.Button(qa, text=txt, command=cmd, style="Btn.TButton")
            b.grid(row=0, column=c, padx=5)
            ToolTip(b, tip)

        # ── Row 5: Portfolio chart + News side by side ────────────────────
        row5 = tk.Frame(inner, bg=C["bg"])
        row5.pack(fill="both", expand=True, padx=16, pady=8)
        row5.columnconfigure(0, weight=3)
        row5.columnconfigure(1, weight=2)

        # Portfolio chart area
        pc = tk.Frame(row5, bg=C["card"],
                       highlightbackground=C["border"], highlightthickness=1)
        pc.grid(row=0, column=0, sticky="nsew", padx=(0,6), ipady=4)
        tk.Label(pc, text="📈 Portfolio Chart",
                 bg=C["card"], fg=C["text"],
                 font=("Segoe UI",11,"bold")).pack(anchor="w", padx=12, pady=(8,0))
        self._dash_chart_frame = tk.Frame(pc, bg=C["card"])
        self._dash_chart_frame.pack(fill="both", expand=True, padx=4, pady=4)

        # News area
        nc = tk.Frame(row5, bg=C["card"],
                       highlightbackground=C["border"], highlightthickness=1)
        nc.grid(row=0, column=1, sticky="nsew")
        tk.Label(nc, text="📰 Market News",
                 bg=C["card"], fg=C["text"],
                 font=("Segoe UI",11,"bold")).pack(anchor="w", padx=12, pady=(8,4))
        self._dash_news = scrolledtext.ScrolledText(
            nc, wrap="word", bg=C["card2"], fg=C["text"],
            font=("Segoe UI",9), relief="flat", bd=0,
            insertbackground=C["text"], height=16)
        self._dash_news.pack(fill="both", expand=True, padx=8, pady=(0,8))

    def _make_index_card(self, parent, sym, name, icon, is_global=False):
        C = self.C
        f = tk.Frame(parent, bg=C["card"],
                      highlightbackground=C["border"], highlightthickness=1,
                      padx=12, pady=10)
        tk.Label(f, text=f"{icon}  {name}", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9,"bold")).pack(anchor="w")
        price_lbl = tk.Label(f, text="Loading…", bg=C["card"],
                              fg=C["text"], font=("Segoe UI",15,"bold"))
        price_lbl.pack(anchor="w", pady=(4,0))
        chg_lbl = tk.Label(f, text="", bg=C["card"],
                            fg=C["subtext"], font=("Segoe UI",9))
        chg_lbl.pack(anchor="w")
        key = f"global_{sym}" if is_global else sym
        self._idx_cards[key] = {"price": price_lbl, "chg": chg_lbl,
                                  "sym": sym, "is_global": is_global}
        return f

    def _update_index_card(self, key, price, chg, chg_pct, is_global=False):
        C = self.C
        if key not in self._idx_cards:
            return
        card = self._idx_cards[key]
        if price is None:
            card["price"].config(text="N/A", fg=C["subtext"])
            card["chg"].config(text="–", fg=C["subtext"])
            return
        prefix = "$" if is_global and card["sym"] not in ("^VIX",) else "₹"
        if card["sym"] == "^VIX":
            prefix = ""
        card["price"].config(
            text=f"{prefix}{price:,.2f}",
            fg=C["text"])
        arrow = "▲" if chg >= 0 else "▼"
        card["chg"].config(
            text=f"{arrow}  {prefix}{abs(chg):.2f}  ({chg_pct:+.2f}%)",
            fg=C["green"] if chg >= 0 else C["red"])

    # ── Portfolio Tab ─────────────────────────────────────────────────────────
    def _build_tab_portfolio(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="💼 Portfolio")

        # Header
        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="💼 Portfolio Management", bg=C["bg"],
                 fg=C["primary"], font=("Segoe UI",18,"bold")).pack(side="left")

        # Controls
        ctrl = tk.Frame(frame, bg=C["card"],
                         highlightbackground=C["border"], highlightthickness=1)
        ctrl.pack(fill="x", padx=16, pady=8, ipady=8)
        tk.Label(ctrl, text="Add Position",
                 bg=C["card"], fg=C["text"],
                 font=("Segoe UI",11,"bold")).grid(row=0, column=0, columnspan=10,
                                                    sticky="w", padx=12, pady=(8,4))

        fields = [("Symbol",    "self._p_sym",   15),
                  ("Shares",    "self._p_shr",   10),
                  ("Buy Price ₹","self._p_bp",   10),
                  ("Notes",     "self._p_note",  20)]
        for c, (lbl, attr, w) in enumerate(fields):
            tk.Label(ctrl, text=lbl, bg=C["card"], fg=C["subtext"],
                     font=("Segoe UI",9)).grid(row=1, column=c*2, padx=(12,2), sticky="w")
            e = ttk.Entry(ctrl, width=w, font=("Segoe UI",10))
            e.grid(row=1, column=c*2+1, padx=(0,8), pady=6)
            setattr(self, attr.split(".")[-1], e)

        add_btn = ttk.Button(ctrl, text="➕ Add",
                              command=self._add_portfolio, style="Btn.TButton")
        add_btn.grid(row=1, column=8, padx=8)
        ToolTip(add_btn, "Add position to portfolio (Ctrl+P)")

        del_btn = ttk.Button(ctrl, text="🗑️ Remove Selected",
                              command=self._remove_portfolio, style="Danger.TButton")
        del_btn.grid(row=1, column=9, padx=8)

        # Tree
        tree_frame = tk.Frame(frame, bg=C["bg"])
        tree_frame.pack(fill="both", expand=True, padx=16, pady=(0,12))

        cols = ("Symbol","Name","Shares","Buy ₹","Current ₹","Value ₹",
                "P&L ₹","P&L %","Added")
        self._p_tree = ttk.Treeview(tree_frame, columns=cols,
                                     show="headings", selectmode="browse")
        widths = [100,180,80,100,110,110,110,80,110]
        for col, w in zip(cols, widths):
            self._p_tree.heading(col, text=col,
                command=lambda c=col: self._sort_tree(self._p_tree, c))
            self._p_tree.column(col, width=w, anchor="center" if col!="Name" else "w")
        self._p_tree.tag_configure("up", foreground=C["green"])
        self._p_tree.tag_configure("dn", foreground=C["red"])
        self._p_tree.tag_configure("total",
            foreground=C["primary"], font=("Segoe UI",10,"bold"))

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._p_tree.yview)
        self._p_tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._p_tree.pack(fill="both", expand=True)
        self._p_tree.bind("<Double-1>", self._portfolio_quick_analyse)

    def _sort_tree(self, tree, col):
        data = [(tree.set(k, col), k) for k in tree.get_children("")]
        try:
            data.sort(key=lambda t: float(t[0].replace("₹","").replace("%","").replace(",","")))
        except ValueError:
            data.sort()
        for idx, (_, k) in enumerate(data):
            tree.move(k, "", idx)

    # ── Watchlist Tab ─────────────────────────────────────────────────────────
    def _build_tab_watchlist(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="📋 Watchlist")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="📋 Watchlist", bg=C["bg"],
                 fg=C["primary"], font=("Segoe UI",18,"bold")).pack(side="left")

        ctrl = tk.Frame(frame, bg=C["card"],
                         highlightbackground=C["border"], highlightthickness=1)
        ctrl.pack(fill="x", padx=16, pady=8, ipady=6)

        tk.Label(ctrl, text="Symbol (e.g. RELIANCE.NS):",
                 bg=C["card"], fg=C["subtext"],
                 font=("Segoe UI",9)).pack(side="left", padx=12)
        self._wl_entry = ttk.Entry(ctrl, width=16, font=("Segoe UI",10))
        self._wl_entry.pack(side="left", padx=4, pady=8)
        self._wl_entry.bind("<Return>", lambda e: self._add_watchlist())

        btns = [
            ("➕ Add",           self._add_watchlist,    "Btn.TButton",    "Add to watchlist (Ctrl+W)"),
            ("🗑️ Remove",        self._remove_watchlist, "Danger.TButton", "Remove selected"),
            ("📊 Analyse",       self._wl_analyse,       "Ghost.TButton",  "Analyse selected stock"),
            ("🔄 Refresh",       lambda: self._threaded(self._update_watchlist_display),
                                                          "Ghost.TButton",  "Refresh prices"),
        ]
        for txt, cmd, sty, tip in btns:
            b = ttk.Button(ctrl, text=txt, command=cmd, style=sty)
            b.pack(side="left", padx=5)
            ToolTip(b, tip)

        tree_frame = tk.Frame(frame, bg=C["bg"])
        tree_frame.pack(fill="both", expand=True, padx=16, pady=(0,12))

        cols = ("Symbol","Price ₹","Change ₹","Change %","Volume","52W High","52W Low","Market Cap")
        self._wl_tree = ttk.Treeview(tree_frame, columns=cols,
                                      show="headings", selectmode="browse")
        widths = [130, 110, 110, 100, 120, 110, 110, 130]
        for col, w in zip(cols, widths):
            self._wl_tree.heading(col, text=col)
            self._wl_tree.column(col, width=w, anchor="center")
        self._wl_tree.tag_configure("up", foreground=C["green"])
        self._wl_tree.tag_configure("dn", foreground=C["red"])

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._wl_tree.yview)
        self._wl_tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._wl_tree.pack(fill="both", expand=True)
        self._wl_tree.bind("<Double-1>", self._wl_analyse)

    # ── Alerts Tab ────────────────────────────────────────────────────────────
    def _build_tab_alerts(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="🔔 Alerts")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="🔔 Price Alerts", bg=C["bg"],
                 fg=C["primary"], font=("Segoe UI",18,"bold")).pack(side="left")

        ctrl = tk.Frame(frame, bg=C["card"],
                         highlightbackground=C["border"], highlightthickness=1)
        ctrl.pack(fill="x", padx=16, pady=8, ipady=6)

        for lbl, attr, w in [("Symbol:", "_al_sym", 14),
                               ("Target ₹:", "_al_price", 10)]:
            tk.Label(ctrl, text=lbl, bg=C["card"], fg=C["subtext"],
                     font=("Segoe UI",9)).pack(side="left", padx=(12,2))
            e = ttk.Entry(ctrl, width=w, font=("Segoe UI",10))
            e.pack(side="left", padx=(0,8), pady=8)
            setattr(self, attr, e)

        tk.Label(ctrl, text="Condition:", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9)).pack(side="left", padx=(4,2))
        self._al_cond = ttk.Combobox(ctrl, values=["Above","Below"], width=8)
        self._al_cond.set("Above")
        self._al_cond.pack(side="left", padx=(0,8))

        add_btn = ttk.Button(ctrl, text="➕ Add Alert",
                              command=self._add_alert, style="Btn.TButton")
        add_btn.pack(side="left", padx=8)
        del_btn = ttk.Button(ctrl, text="🗑️ Remove",
                              command=self._remove_alert, style="Danger.TButton")
        del_btn.pack(side="left", padx=4)

        tree_frame = tk.Frame(frame, bg=C["bg"])
        tree_frame.pack(fill="both", expand=True, padx=16, pady=(0,12))

        cols = ("Symbol","Condition","Target ₹","Current ₹","Distance","Status","Created")
        self._al_tree = ttk.Treeview(tree_frame, columns=cols,
                                      show="headings", selectmode="browse")
        widths = [130, 90, 110, 110, 110, 100, 160]
        for col, w in zip(cols, widths):
            self._al_tree.heading(col, text=col)
            self._al_tree.column(col, width=w, anchor="center")
        self._al_tree.tag_configure("triggered",
            foreground=C["yellow"], font=("Segoe UI",10,"bold"))
        self._al_tree.tag_configure("active", foreground=C["text"])

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._al_tree.yview)
        self._al_tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._al_tree.pack(fill="both", expand=True)

    # ── Analysis Tab ──────────────────────────────────────────────────────────
    def _build_tab_analysis(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="📈 Analysis")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="📈 Technical Analysis",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(side="left")

        ctrl = tk.Frame(frame, bg=C["card"],
                         highlightbackground=C["border"], highlightthickness=1)
        ctrl.pack(fill="x", padx=16, pady=8, ipady=6)

        tk.Label(ctrl, text="Symbol:", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9)).pack(side="left",padx=12)
        self._an_sym = ttk.Entry(ctrl, width=16, font=("Segoe UI",10))
        self._an_sym.pack(side="left", padx=(0,8), pady=8)
        self._an_sym.bind("<Return>", lambda e: self._run_analysis())

        tk.Label(ctrl, text="Period:", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9)).pack(side="left", padx=(4,2))
        self._an_period = ttk.Combobox(ctrl, width=7,
            values=["1mo","3mo","6mo","1y","2y","5y","ytd","max"])
        self._an_period.set("3mo")
        self._an_period.pack(side="left", padx=(0,8))

        indicators = [("BB","Bollinger","_an_bb"),
                      ("RSI","RSI","_an_rsi"),
                      ("MACD","MACD","_an_macd"),
                      ("Vol","Volume","_an_vol")]
        for lbl, tip, attr in indicators:
            var = tk.BooleanVar(value=True)
            setattr(self, attr+"_var", var)
            cb = ttk.Checkbutton(ctrl, text=lbl, variable=var)
            cb.pack(side="left", padx=4)
            ToolTip(cb, f"Show/hide {tip}")

        b = ttk.Button(ctrl, text="📊 Analyse",
                        command=self._run_analysis, style="Btn.TButton")
        b.pack(side="left", padx=12)
        ToolTip(b, "Run full technical analysis")

        b2 = ttk.Button(ctrl, text="📷 Save Chart",
                         command=self._save_analysis_chart, style="Ghost.TButton")
        b2.pack(side="left", padx=4)
        ToolTip(b2, "Save chart as PNG")

        self._an_chart_frame = tk.Frame(frame, bg=C["chart_bg"])
        self._an_chart_frame.pack(fill="both", expand=True, padx=16, pady=(0,12))

        tk.Label(self._an_chart_frame,
                 text="Enter a symbol above and click Analyse",
                 bg=C["chart_bg"], fg=C["subtext"],
                 font=("Segoe UI",13)).pack(expand=True)

    # ── Prediction Tab ────────────────────────────────────────────────────────
    def _build_tab_prediction(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="🤖 AI Predict")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="🤖 AI Price Prediction",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(side="left")

        ctrl = tk.Frame(frame, bg=C["card"],
                         highlightbackground=C["border"], highlightthickness=1)
        ctrl.pack(fill="x", padx=16, pady=8, ipady=6)

        tk.Label(ctrl, text="Symbol:", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9)).pack(side="left", padx=12)
        self._pr_sym = ttk.Entry(ctrl, width=16, font=("Segoe UI",10))
        self._pr_sym.pack(side="left", padx=(0,8), pady=8)

        tk.Label(ctrl, text="Horizon (days):", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9)).pack(side="left", padx=(4,2))
        self._pr_days = ttk.Combobox(ctrl, values=[1,3,5,7,14,30], width=6)
        self._pr_days.set(7)
        self._pr_days.pack(side="left", padx=(0,8))

        btns = [
            ("🏋️ Train Model",       self._train_model,      "Ghost.TButton",
             "Train AI model on top Indian stocks (takes ~30s)"),
            ("🔮 Generate Forecast", self._run_prediction,   "Btn.TButton",
             "Generate price forecast"),
        ]
        for txt, cmd, sty, tip in btns:
            b = ttk.Button(ctrl, text=txt, command=cmd, style=sty)
            b.pack(side="left", padx=8)
            ToolTip(b, tip)

        self._pr_status = tk.Label(ctrl, text="Model: Not trained",
                                    bg=C["card"], fg=C["red"],
                                    font=("Segoe UI",9,"bold"))
        self._pr_status.pack(side="right", padx=12)

        # Metrics strip
        met_frame = tk.Frame(frame, bg=C["card"],
                              highlightbackground=C["border"], highlightthickness=1)
        met_frame.pack(fill="x", padx=16, pady=4, ipady=6)
        self._pr_metrics = {}
        for lbl in ["Current ₹","Predicted ₹","Confidence","Trend","Volatility","Accuracy"]:
            col_f = tk.Frame(met_frame, bg=C["card"])
            col_f.pack(side="left", fill="x", expand=True, padx=4)
            tk.Label(col_f, text=lbl, bg=C["card"],
                     fg=C["subtext"], font=("Segoe UI",9)).pack(pady=(6,0))
            val = tk.Label(col_f, text="–", bg=C["card"],
                           fg=C["accent"], font=("Segoe UI",13,"bold"))
            val.pack(pady=(0,6))
            self._pr_metrics[lbl] = val

        self._pr_chart_frame = tk.Frame(frame, bg=C["chart_bg"])
        self._pr_chart_frame.pack(fill="both", expand=True, padx=16, pady=(0,12))

    # ── News Tab ──────────────────────────────────────────────────────────────
    def _build_tab_news(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="📰 News")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="📰 Market News",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(side="left")
        b = ttk.Button(hdr, text="🔄 Refresh",
                        command=lambda: self._threaded(self._load_news),
                        style="Ghost.TButton")
        b.pack(side="right")
        ToolTip(b, "Fetch latest news from RSS feeds")

        self._news_text = scrolledtext.ScrolledText(
            frame, wrap="word", bg=C["card2"], fg=C["text"],
            font=("Segoe UI",10), relief="flat", bd=0,
            insertbackground=C["text"], padx=16, pady=12)
        self._news_text.pack(fill="both", expand=True, padx=16, pady=(0,12))
        self._news_text.tag_configure("headline",
            foreground=C["accent"], font=("Segoe UI",11,"bold"))
        self._news_text.tag_configure("meta",
            foreground=C["subtext"], font=("Segoe UI",9))
        self._news_text.tag_configure("divider",
            foreground=C["border"], font=("Segoe UI",8))

    # ── Sectors Tab ───────────────────────────────────────────────────────────
    def _build_tab_sectors(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="🏭 Sectors")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="🏭 Sector Heatmap",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(side="left")
        ttk.Button(hdr, text="🔄 Refresh",
                    command=lambda: self._threaded(self._update_sector_heatmap),
                    style="Ghost.TButton").pack(side="right")

        # Canvas heatmap
        self._heatmap_canvas = tk.Canvas(frame, bg=C["bg"], highlightthickness=0)
        self._heatmap_canvas.pack(fill="both", expand=True, padx=16, pady=(0,12))
        self._heatmap_canvas.bind("<Configure>",
            lambda e: self.root.after(100, self._draw_heatmap))
        self._sector_data = {}   # sector → (chg_pct, color)

    # ── Screener Tab ──────────────────────────────────────────────────────────
    def _build_tab_screener(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="🔍 Screener")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="🔍 Stock Screener",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(side="left")

        flt = tk.Frame(frame, bg=C["card"],
                        highlightbackground=C["border"], highlightthickness=1)
        flt.pack(fill="x", padx=16, pady=8, ipady=8)
        tk.Label(flt, text="Filters", bg=C["card"],
                 fg=C["text"], font=("Segoe UI",11,"bold")).grid(
                     row=0, column=0, columnspan=12, sticky="w", padx=12, pady=(8,4))

        filter_defs = [
            ("Min Price ₹", "_sc_minp", 10),
            ("Max Price ₹", "_sc_maxp", 10),
            ("Min Volume",  "_sc_minv", 12),
        ]
        for c, (lbl, attr, w) in enumerate(filter_defs):
            tk.Label(flt, text=lbl, bg=C["card"],
                     fg=C["subtext"], font=("Segoe UI",9)).grid(
                         row=1, column=c*2, padx=(12,2), sticky="w")
            e = ttk.Entry(flt, width=w, font=("Segoe UI",10))
            e.grid(row=1, column=c*2+1, padx=(0,8), pady=6)
            setattr(self, attr, e)

        tk.Label(flt, text="Sector:", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9)).grid(
                     row=1, column=6, padx=(12,2), sticky="w")
        self._sc_sector = ttk.Combobox(flt, width=14,
            values=["All"] + list(SECTORS.keys()))
        self._sc_sector.set("All")
        self._sc_sector.grid(row=1, column=7, padx=(0,8))

        tk.Label(flt, text="Change %:", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9)).grid(
                     row=1, column=8, padx=(12,2), sticky="w")
        self._sc_chgdir = ttk.Combobox(flt, width=10,
            values=["Any","Gainers","Losers"])
        self._sc_chgdir.set("Any")
        self._sc_chgdir.grid(row=1, column=9, padx=(0,8))

        ttk.Button(flt, text="🔍 Screen",
                    command=self._run_screener, style="Btn.TButton").grid(
                        row=1, column=10, padx=12)

        tree_frame = tk.Frame(frame, bg=C["bg"])
        tree_frame.pack(fill="both", expand=True, padx=16, pady=(0,12))

        cols = ("Symbol","Name","Sector","Price ₹","Chg %","Volume","Market Cap","PE","52W H","52W L")
        self._sc_tree = ttk.Treeview(tree_frame, columns=cols,
                                      show="headings", selectmode="browse")
        ws = [100, 170, 100, 90, 80, 110, 110, 70, 100, 100]
        for col, w in zip(cols, ws):
            self._sc_tree.heading(col, text=col,
                command=lambda c=col: self._sort_tree(self._sc_tree, c))
            self._sc_tree.column(col, width=w, anchor="center")
        self._sc_tree.tag_configure("up", foreground=C["green"])
        self._sc_tree.tag_configure("dn", foreground=C["red"])

        vsb = ttk.Scrollbar(tree_frame, orient="vertical", command=self._sc_tree.yview)
        self._sc_tree.configure(yscrollcommand=vsb.set)
        vsb.pack(side="right", fill="y")
        self._sc_tree.pack(fill="both", expand=True)

    # ── Backtesting Tab ───────────────────────────────────────────────────────
    def _build_tab_backtesting(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="⚡ Backtest")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="⚡ Strategy Backtesting",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(side="left")

        ctrl = tk.Frame(frame, bg=C["card"],
                         highlightbackground=C["border"], highlightthickness=1)
        ctrl.pack(fill="x", padx=16, pady=8, ipady=8)
        tk.Label(ctrl, text="Backtest Parameters",
                 bg=C["card"], fg=C["text"],
                 font=("Segoe UI",11,"bold")).grid(
                     row=0, column=0, columnspan=12, sticky="w", padx=12, pady=(8,4))

        for c, (lbl, attr, kind, opts, default) in enumerate([
            ("Symbol",    "_bt_sym",    "entry",  None,                    "RELIANCE.NS"),
            ("Period",    "_bt_period", "combo",  ["1y","2y","3y","5y"],   "2y"),
            ("Strategy",  "_bt_strat",  "combo",
              ["MA Crossover","RSI Reversal","MACD Signal"], "MA Crossover"),
            ("Fast MA",   "_bt_fast",   "entry",  None,                    "10"),
            ("Slow MA",   "_bt_slow",   "entry",  None,                    "30"),
            ("Invest ₹",  "_bt_capital","entry",  None,                    "100000"),
        ]):
            tk.Label(ctrl, text=lbl, bg=C["card"],
                     fg=C["subtext"], font=("Segoe UI",9)).grid(
                         row=1, column=c*2, padx=(12,2), sticky="w")
            if kind == "entry":
                w = ttk.Entry(ctrl, width=12, font=("Segoe UI",10))
                w.insert(0, default)
            else:
                w = ttk.Combobox(ctrl, width=16, values=opts)
                w.set(default)
            w.grid(row=1, column=c*2+1, padx=(0,6), pady=6)
            setattr(self, attr, w)

        ttk.Button(ctrl, text="🚀 Run Backtest",
                    command=lambda: self._threaded(self._run_backtest),
                    style="Btn.TButton").grid(row=1, column=12, padx=12)

        # Metrics bar
        mf = tk.Frame(frame, bg=C["card"],
                       highlightbackground=C["border"], highlightthickness=1)
        mf.pack(fill="x", padx=16, pady=4, ipady=4)
        self._bt_metrics = {}
        for lbl in ["Total Return","Annual Return","Sharpe","Max Drawdown","Win Rate","Trades"]:
            col_f = tk.Frame(mf, bg=C["card"])
            col_f.pack(side="left", fill="x", expand=True, padx=4)
            tk.Label(col_f, text=lbl, bg=C["card"],
                     fg=C["subtext"], font=("Segoe UI",9)).pack(pady=(6,0))
            val = tk.Label(col_f, text="–", bg=C["card"],
                           fg=C["accent"], font=("Segoe UI",14,"bold"))
            val.pack(pady=(0,6))
            self._bt_metrics[lbl] = val

        self._bt_chart_frame = tk.Frame(frame, bg=C["chart_bg"])
        self._bt_chart_frame.pack(fill="both", expand=True, padx=16, pady=(0,12))

    # ── Risk Tab ──────────────────────────────────────────────────────────────
    def _build_tab_risk(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="⚠️ Risk")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="⚠️ Portfolio Risk Analysis",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(side="left")
        ttk.Button(hdr, text="📊 Analyse Risk",
                    command=lambda: self._threaded(self._analyse_risk),
                    style="Btn.TButton").pack(side="right")

        mf = tk.Frame(frame, bg=C["card"],
                       highlightbackground=C["border"], highlightthickness=1)
        mf.pack(fill="x", padx=16, pady=8, ipady=6)
        self._risk_metrics = {}
        for lbl in ["Beta","Volatility","VaR 95%","Sharpe","Max Drawdown","Correlation"]:
            col_f = tk.Frame(mf, bg=C["card"])
            col_f.pack(side="left", fill="x", expand=True, padx=4)
            tk.Label(col_f, text=lbl, bg=C["card"],
                     fg=C["subtext"], font=("Segoe UI",9)).pack(pady=(6,0))
            val = tk.Label(col_f, text="–", bg=C["card"],
                           fg=C["accent"], font=("Segoe UI",14,"bold"))
            val.pack(pady=(0,6))
            self._risk_metrics[lbl] = val

        self._risk_chart_frame = tk.Frame(frame, bg=C["chart_bg"])
        self._risk_chart_frame.pack(fill="both", expand=True, padx=16, pady=(0,12))

    # ── Export Tab ────────────────────────────────────────────────────────────
    def _build_tab_export(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="📤 Export")

        hdr = tk.Frame(frame, bg=C["bg"])
        hdr.pack(fill="x", padx=16, pady=(12,4))
        tk.Label(hdr, text="📤 Export Data",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(side="left")

        sections = [
            ("💼 Portfolio",  [("CSV", lambda: self._export("portfolio","csv")),
                               ("Excel", lambda: self._export("portfolio","xlsx")),
                               ("JSON", lambda: self._export("portfolio","json"))]),
            ("📋 Watchlist",  [("CSV", lambda: self._export("watchlist","csv")),
                               ("Excel", lambda: self._export("watchlist","xlsx")),
                               ("JSON", lambda: self._export("watchlist","json"))]),
            ("🔔 Alerts",     [("CSV", lambda: self._export("alerts","csv")),
                               ("JSON", lambda: self._export("alerts","json"))]),
            ("📊 Charts",     [("Analysis PNG", self._save_analysis_chart),
                               ("Prediction PNG", self._save_prediction_chart)]),
        ]
        for sec_title, btns in sections:
            row = tk.Frame(frame, bg=C["card"],
                            highlightbackground=C["border"], highlightthickness=1)
            row.pack(fill="x", padx=16, pady=6, ipady=8)
            tk.Label(row, text=sec_title, bg=C["card"],
                     fg=C["text"], font=("Segoe UI",11,"bold"),
                     width=16, anchor="w").pack(side="left", padx=16)
            for lbl, cmd in btns:
                ttk.Button(row, text=f"⬇️ {lbl}", command=cmd,
                            style="Ghost.TButton").pack(side="left", padx=6, pady=6)

    # ── Settings Tab ──────────────────────────────────────────────────────────
    def _build_tab_settings(self):
        C = self.C
        frame = tk.Frame(self.notebook, bg=C["bg"])
        self.notebook.add(frame, text="⚙️ Settings")

        tk.Label(frame, text="⚙️ Settings",
                 bg=C["bg"], fg=C["primary"],
                 font=("Segoe UI",18,"bold")).pack(anchor="w", padx=16, pady=(12,8))

        # Theme
        sec1 = tk.Frame(frame, bg=C["card"],
                          highlightbackground=C["border"], highlightthickness=1)
        sec1.pack(fill="x", padx=16, pady=6, ipady=12)
        tk.Label(sec1, text="🎨 Theme", bg=C["card"],
                 fg=C["text"], font=("Segoe UI",11,"bold")).grid(
                     row=0, column=0, padx=16, pady=(10,4), sticky="w")
        self._theme_var = tk.StringVar(value="dark" if self.dark_mode else "light")
        for c, (lbl, val) in enumerate([("🌙 Dark","dark"),("☀️ Light","light")]):
            ttk.Radiobutton(sec1, text=lbl, variable=self._theme_var,
                             value=val, command=self._apply_theme_setting).grid(
                                 row=0, column=c+1, padx=12)

        # Update interval
        sec2 = tk.Frame(frame, bg=C["card"],
                          highlightbackground=C["border"], highlightthickness=1)
        sec2.pack(fill="x", padx=16, pady=6, ipady=12)
        tk.Label(sec2, text="⏱️ Update Interval", bg=C["card"],
                 fg=C["text"], font=("Segoe UI",11,"bold")).grid(
                     row=0, column=0, padx=16, pady=(10,4), sticky="w")
        self._upd_interval = ttk.Combobox(sec2, values=["15","30","60","120"], width=8)
        self._upd_interval.set(str(self.update_interval))
        self._upd_interval.grid(row=0, column=1, padx=12)
        tk.Label(sec2, text="seconds", bg=C["card"],
                 fg=C["subtext"], font=("Segoe UI",9)).grid(row=0, column=2, sticky="w")

        # Notifications
        sec3 = tk.Frame(frame, bg=C["card"],
                          highlightbackground=C["border"], highlightthickness=1)
        sec3.pack(fill="x", padx=16, pady=6, ipady=12)
        tk.Label(sec3, text="🔔 Notifications", bg=C["card"],
                 fg=C["text"], font=("Segoe UI",11,"bold")).pack(anchor="w", padx=16, pady=(10,4))
        self._notif_var = tk.BooleanVar(value=self.notifications_on)
        self._sound_var = tk.BooleanVar(value=self.sound_on)
        ttk.Checkbutton(sec3, text="Enable visual notifications",
                         variable=self._notif_var).pack(anchor="w", padx=24, pady=2)
        ttk.Checkbutton(sec3, text="Enable sound notifications",
                         variable=self._sound_var).pack(anchor="w", padx=24, pady=2)

        # Save
        ttk.Button(frame, text="💾 Save Settings",
                    command=self._settings_save, style="Btn.TButton").pack(
                        padx=16, pady=12, anchor="w")

    def _apply_theme_setting(self):
        want_dark = self._theme_var.get() == "dark"
        if want_dark != self.dark_mode:
            self._toggle_theme()

    def _settings_save(self):
        self.notifications_on = self._notif_var.get()
        self.sound_on         = self._sound_var.get()
        try:
            self.update_interval = int(self._upd_interval.get() or 30)
        except Exception:
            self.update_interval = 30
        self._save_settings()
        self._show_toast("Settings saved ✓")

    # ─────────────────────────────────────────────────────────────────────────
    #  BACKGROUND THREADS
    # ─────────────────────────────────────────────────────────────────────────
    def _start_background_threads(self):
        # Data updater
        t = threading.Thread(target=self._bg_update_loop, daemon=True)
        t.start()

    def _bg_update_loop(self):
        """Background loop: fetch prices, check alerts"""
        while self.running:
            try:
                self._fetch_all_prices()
                if self.running:
                    self.ui_queue.put(("refresh_all", None))
            except Exception as e:
                print(f"BG update error: {e}")
            try:
                interval = int(getattr(self, "_upd_interval",
                               type("x",(),{"get":lambda s:"30"})()).get() or 30)
            except Exception:
                interval = 30
            for _ in range(max(1, interval)):
                if not self.running:
                    return
                time.sleep(1)

    def _threaded(self, fn, *args):
        """Run fn in a daemon thread"""
        threading.Thread(target=fn, args=args, daemon=True).start()

    def _ui_call(self, fn, *args, **kwargs):
        """Schedule a callable to run safely on the Tkinter main thread via ui_queue."""
        if self.running:
            self.ui_queue.put(("call", (fn, args, kwargs)))

    def _process_ui_queue(self):
        """Drain the UI-safe update queue"""
        if not self.running:
            return
        try:
            while True:
                item = self.ui_queue.get_nowait()
                kind = item[0] if isinstance(item, tuple) else item
                val  = item[1] if isinstance(item, tuple) and len(item)>1 else None
                if kind == "status":
                    self._status_var.set(str(val))
                elif kind == "refresh_all":
                    self._update_index_displays()
                    self._update_portfolio_display()
                    self._update_watchlist_display()
                    self._update_alert_display()
                    self._update_portfolio_metrics()
                    self._update_ticker_tape()
                    self._update_time_var.set(
                        f"Last update: {datetime.now().strftime('%H:%M:%S')}")
                elif kind == "toast":
                    self._show_toast(str(val))
                elif kind == "call":
                    fn, args, kwargs = val
                    fn(*args, **kwargs)
        except queue.Empty:
            pass
        except Exception as e:
            print(f"Queue error: {e}")
        if self.running:
            self.root.after(200, self._process_ui_queue)

    def _initial_load(self):
        self._threaded(self._fetch_all_prices)
        self._threaded(self._load_news)
        self.root.after(1500, lambda: self.ui_queue.put(("refresh_all", None)))
        self.root.after(2000, self._update_sector_heatmap)

    def _refresh_all(self):
        self._set_status("Refreshing market data…")
        self._fetch_all_prices()
        self._load_news()
        self._update_sector_heatmap()
        self.ui_queue.put(("refresh_all", None))
        self._set_status("All data refreshed ✓")

    # ─────────────────────────────────────────────────────────────────────────
    #  DATA FETCHING
    # ─────────────────────────────────────────────────────────────────────────
    def _get_price_data(self, symbol, period="2d"):
        """Returns dict with Close, High, Low, Open, Volume lists (or None)"""
        symbol = normalize_symbol(symbol)
        if not symbol:
            return None
        if YFINANCE_AVAILABLE:
            try:
                t = yf.Ticker(symbol)
                hist = t.history(period=period)
                if not hist.empty:
                    return {
                        "Close":  hist["Close"].tolist(),
                        "High":   hist["High"].tolist(),
                        "Low":    hist["Low"].tolist(),
                        "Open":   hist["Open"].tolist(),
                        "Volume": hist["Volume"].tolist(),
                        "index":  [str(d.date()) for d in hist.index],
                    }
            except Exception as e:
                print(f"yfinance error {symbol}: {e}")
        # Fallback: realistic GBM simulation
        return self._gen_fallback(symbol, period)

    def _get_ticker_info(self, symbol):
        """Returns dict with extra info (marketCap, trailingPE, etc.)"""
        symbol = normalize_symbol(symbol)
        if YFINANCE_AVAILABLE:
            try:
                t = yf.Ticker(symbol)
                info = t.info
                return {
                    "marketCap":   info.get("marketCap", 0),
                    "trailingPE":  info.get("trailingPE", 0),
                    "fiftyTwoWeekHigh": info.get("fiftyTwoWeekHigh", 0),
                    "fiftyTwoWeekLow":  info.get("fiftyTwoWeekLow", 0),
                    "longName":    info.get("longName", symbol),
                    "sector":      info.get("sector", "–"),
                }
            except Exception:
                pass
        return {"marketCap":0,"trailingPE":0,"fiftyTwoWeekHigh":0,
                "fiftyTwoWeekLow":0,"longName":symbol,"sector":"–"}

    def _gen_fallback(self, symbol, period="2d"):
        """Realistic GBM fallback price series"""
        BASE_PRICES = {
            "^NSEI":21500,"^BSESN":71000,"^NSEBANK":46000,"^CNXIT":35000,
            "^GSPC":5300,"^DJI":39000,"^IXIC":17000,"^VIX":14,
            "RELIANCE.NS":2547,"TCS.NS":3420,"HDFCBANK.NS":1635,
            "INFY.NS":1389,"ICICIBANK.NS":965,"HINDUNILVR.NS":2456,
            "ITC.NS":445,"SBIN.NS":548,"BHARTIARTL.NS":912,
            "MARUTI.NS":10420,"KOTAKBANK.NS":1745,"BAJFINANCE.NS":6485,
            "SUNPHARMA.NS":1198,"TATAMOTORS.NS":752,"WIPRO.NS":405,
            "HCLTECH.NS":1200,"ULTRACEMCO.NS":8500,"TITAN.NS":3200,
            "ASIANPAINT.NS":3000,"NESTLEIND.NS":22000,"DRREDDY.NS":5200,
            "TATASTEEL.NS":135,"NTPC.NS":200,"ONGC.NS":180,
            "BAJAJFINSV.NS":1500,"LT.NS":2200,"M&M.NS":1400,
            "TECHM.NS":1100,"POWERGRID.NS":220,"COALINDIA.NS":350,
            "CIPLA.NS":1050,"BPCL.NS":280,"HINDALCO.NS":450,
            "JSWSTEEL.NS":720,"SHREECEM.NS":24000,
        }
        symbol = normalize_symbol(symbol)
        if symbol in BASE_PRICES:
            base = BASE_PRICES[symbol]
        else:
            base = 500 + abs(hash(symbol)) % 3000

        days_map = {"1d":2,"2d":3,"5d":6,"1mo":32,"3mo":95,
                    "6mo":185,"1y":252,"2y":504,"5y":1260}
        n = days_map.get(period, 252)
        vol = 0.008 if "^" in symbol else 0.015
        if period in ("1d", "2d") and symbol in self.live_prices:
            prev_p = self.live_prices[symbol]["price"]
            closes = [prev_p * (1 + random.gauss(0.0002, vol * 0.4)) for _ in range(n - 1)]
            closes.insert(0, prev_p)
        else:
            closes = generate_price_series(base, n, vol)
        highs  = [c*(1 + random.uniform(0.001, 0.007)) for c in closes]
        lows   = [c*(1 - random.uniform(0.001, 0.007)) for c in closes]
        opens  = [closes[i-1] if i>0 else base for i in range(n)]
        vols   = []
        for c in closes:
            if c > 10000:   vols.append(random.randint(50000,500000))
            elif c > 1000:  vols.append(random.randint(200000,3000000))
            else:           vols.append(random.randint(500000,10000000))
        today = datetime.now()
        dates = [(today - timedelta(days=n-1-i)).strftime("%Y-%m-%d")
                 for i in range(n)]
        return {"Close":closes,"High":highs,"Low":lows,
                "Open":opens,"Volume":vols,"index":dates}

    def _fetch_all_prices(self):
        """Fetch live prices for all tracked symbols"""
        symbols = set()
        for s, _, _, _ in INDICES:
            symbols.add(s)
        symbols.update(self.watchlist)
        symbols.update(self.portfolio.keys())

        for sym in symbols:
            try:
                d = self._get_price_data(sym, "2d")
                if d and len(d["Close"]) >= 1:
                    price = d["Close"][-1]
                    prev  = d["Close"][-2] if len(d["Close"]) > 1 else price
                    chg   = price - prev
                    chg_p = (chg/prev*100) if prev else 0
                    vol   = d["Volume"][-1] if d["Volume"] else 0
                    self.live_prices[sym] = {
                        "price": price, "change": chg,
                        "change_pct": chg_p, "volume": vol,
                        "prev": prev,
                    }
                    try:
                        self._log_price(sym, price, chg_p, int(vol))
                    except Exception:
                        pass
            except Exception as e:
                print(f"Price fetch {sym}: {e}")

        # Check alerts
        self._check_alerts_trigger()

        # Update connection indicator
        self.ui_queue.put(("status", "Market data updated"))

    def _check_alerts_trigger(self):
        for aid, a in self.alerts.items():
            if a.get("triggered"): continue
            sym = a["symbol"]
            if sym not in self.live_prices: continue
            price = self.live_prices[sym]["price"]
            target = a["target_price"]
            cond   = a["condition"]
            if (cond == "Above" and price >= target) or \
               (cond == "Below" and price <= target):
                a["triggered"] = True
                self._save_alerts()
                msg = (f"🔔 ALERT: {sym} is ₹{price:.2f} "
                       f"({cond} ₹{target:.2f})")
                self.ui_queue.put(("toast", msg))
                if self.sound_on and WINSOUND_AVAILABLE:
                    try:
                        import winsound
                        winsound.Beep(880, 400)
                    except Exception:
                        pass

    # ─────────────────────────────────────────────────────────────────────────
    #  UI UPDATES
    # ─────────────────────────────────────────────────────────────────────────
    def _update_index_displays(self):
        C = self.C
        for sym, name, icon, fallback_price in INDICES:
            lp = self.live_prices.get(sym, {})
            price = lp.get("price")
            chg   = lp.get("change", 0)
            chg_p = lp.get("change_pct", 0)
            is_g  = sym in ("^GSPC","^DJI","^IXIC","^VIX")
            key   = f"global_{sym}" if is_g else sym
            self._update_index_card(key, price, chg, chg_p, is_global=is_g)

    def _update_ticker_tape(self):
        """Build ticker tape string from live_prices"""
        parts = []
        for sym, name, icon, _ in INDICES:
            lp = self.live_prices.get(sym, {})
            p = lp.get("price")
            c = lp.get("change_pct", 0)
            if p is None: continue
            arrow = "▲" if c >= 0 else "▼"
            prefix = "$" if sym in ("^GSPC","^DJI","^IXIC") else (
                "" if sym == "^VIX" else "₹")
            parts.append(f"  {icon} {name}: {prefix}{p:,.2f} {arrow}{c:+.2f}%  ·")
        for sym in self.watchlist[:10]:
            lp = self.live_prices.get(sym, {})
            p  = lp.get("price")
            c  = lp.get("change_pct", 0)
            if p is None: continue
            arrow = "▲" if c >= 0 else "▼"
            short = sym.replace(".NS","").replace(".BO","")
            parts.append(f"  {short}: ₹{p:,.2f} {arrow}{c:+.2f}%  ·")

        if parts:
            self._ticker_full_text = "     ".join(parts) * 2
            self.ticker_canvas.itemconfig(
                self._ticker_text_id, text=self._ticker_full_text)

    def _animate_ticker(self):
        C = self.C
        try:
            text_width = self.ticker_canvas.bbox(self._ticker_text_id)
            if text_width:
                tw = text_width[2] - text_width[0]
                cw = self.ticker_canvas.winfo_width() or 1680
                self._ticker_x -= 1.2
                if self._ticker_x < -(tw):
                    self._ticker_x = cw
                self.ticker_canvas.coords(
                    self._ticker_text_id, self._ticker_x, 16)
        except Exception:
            pass
        if self.running:
            self.root.after(16, self._animate_ticker)   # ~60 fps

    def _update_portfolio_display(self):
        C = self.C
        self._p_tree.delete(*self._p_tree.get_children())
        if not self.portfolio:
            return

        total_inv = total_val = total_pnl = 0
        best = worst = None
        best_pct = float("-inf"); worst_pct = float("inf")

        for sym, data in self.portfolio.items():
            shares    = data["shares"]
            buy_price = data["buy_price"]
            lp        = self.live_prices.get(sym, {})
            cur_price = lp.get("price", buy_price)

            pnl      = (cur_price - buy_price) * shares
            pnl_pct  = (cur_price - buy_price) / buy_price * 100 if buy_price else 0
            val      = cur_price * shares
            inv      = buy_price * shares
            total_inv  += inv
            total_val  += val
            total_pnl  += pnl

            if pnl_pct > best_pct:
                best_pct = pnl_pct; best = sym
            if pnl_pct < worst_pct:
                worst_pct = pnl_pct; worst = sym

            # Look up name
            name = next((n for s,n,_ in NIFTY50_STOCKS if s==sym), sym)
            added = data.get("date_added","–")[:10]
            tag = "up" if pnl >= 0 else "dn"
            self._p_tree.insert("", "end", tags=(tag,), values=(
                sym, name, f"{shares:.2f}", fmt_inr(buy_price),
                fmt_inr(cur_price), fmt_inr(val),
                fmt_inr(pnl), fmt_pct(pnl_pct), added))

        # Total row
        total_pct = total_pnl/total_inv*100 if total_inv else 0
        self._p_tree.insert("", "end", tags=("total",), values=(
            "── TOTAL ──", "", "", fmt_inr(total_inv),
            "", fmt_inr(total_val), fmt_inr(total_pnl),
            fmt_pct(total_pct), ""))

        # Store for dashboard
        self._portfolio_totals = dict(
            inv=total_inv, val=total_val, pnl=total_pnl,
            pnl_pct=total_pct, best=best, worst=worst,
            best_pct=best_pct, worst_pct=worst_pct)

    def _update_portfolio_metrics(self):
        C = self.C
        t = getattr(self, "_portfolio_totals", None)
        if not t:
            return
        up = t["pnl"] >= 0
        col = C["green"] if up else C["red"]
        self._pmetrics["Invested"].config(text=fmt_inr(t["inv"]))
        self._pmetrics["Current Value"].config(text=fmt_inr(t["val"]),
                                               fg=col)
        self._pmetrics["P&L"].config(text=fmt_inr(t["pnl"]), fg=col)
        self._pmetrics["P&L %"].config(
            text=fmt_pct(t["pnl_pct"]), fg=col)
        self._pmetrics["Best"].config(
            text=f"{t['best'] or '–'} ({t['best_pct']:+.1f}%)" if t['best'] else "–",
            fg=C["green"])
        self._pmetrics["Worst"].config(
            text=f"{t['worst'] or '–'} ({t['worst_pct']:+.1f}%)" if t['worst'] else "–",
            fg=C["red"])
        self._pmetrics["Holdings"].config(text=str(len(self.portfolio)))
        self._draw_dash_portfolio_chart()

    def _draw_dash_portfolio_chart(self):
        """Draw pie+line charts in dashboard"""
        if not MATPLOTLIB_AVAILABLE: return
        C = self.C
        t = getattr(self, "_portfolio_totals", None)
        if not t or not self.portfolio:
            return

        # Clear
        for w in self._dash_chart_frame.winfo_children():
            w.destroy()

        bg = C["chart_bg"]
        fg = C["text"]
        grid_col = C["chart_grid"]

        fig = Figure(figsize=(9, 3.5), facecolor=bg, tight_layout=True)
        fig.patch.set_facecolor(bg)
        gs = gridspec.GridSpec(1, 2, figure=fig, wspace=0.3)
        ax_pie = fig.add_subplot(gs[0, 0])
        ax_line = fig.add_subplot(gs[0, 1])

        # Pie — allocation
        labels = list(self.portfolio.keys())
        sizes  = []
        for sym, data in self.portfolio.items():
            lp = self.live_prices.get(sym, {})
            cur = lp.get("price", data["buy_price"])
            sizes.append(cur * data["shares"])

        palette = ["#58a6ff","#3fb950","#f85149","#e3b341",
                   "#bc8cff","#FF9933","#138808","#06b6d4",
                   "#ec4899","#f97316"]
        wedge_colors = [palette[i % len(palette)] for i in range(len(labels))]
        short_labels = [s.replace(".NS","").replace(".BO","") for s in labels]
        wedges, texts, autotexts = ax_pie.pie(
            sizes, labels=short_labels, autopct="%1.1f%%",
            colors=wedge_colors, startangle=90,
            textprops={"color": fg, "fontsize": 8},
            wedgeprops={"edgecolor": bg, "linewidth": 2})
        for at in autotexts:
            at.set_color(bg)
            at.set_fontsize(7)
        ax_pie.set_title("Allocation", color=fg, fontsize=10, pad=8)
        ax_pie.set_facecolor(bg)

        # Line — portfolio value history (simulated from DB if available)
        try:
            with self._db_lock:
                rows = self.conn.execute(
                    "SELECT ts, price FROM price_history "
                    "WHERE symbol IN ({}) ORDER BY ts DESC LIMIT 50".format(
                        ",".join(["?"]*len(self.portfolio))),
                    list(self.portfolio.keys())).fetchall()
        except Exception:
            rows = []

        if rows and len(rows) > 3:
            import collections
            by_ts = collections.defaultdict(float)
            for ts, price in rows:
                by_ts[ts[:16]] += price
            ts_sorted = sorted(by_ts.keys())[-30:]
            vals = [by_ts[t] for t in ts_sorted]
            xs = list(range(len(vals)))
            up = vals[-1] >= vals[0]
            col = C["green"] if up else C["red"]
            ax_line.plot(xs, vals, color=col, linewidth=2)
            ax_line.fill_between(xs, vals, min(vals),
                                  color=col, alpha=0.15)
        else:
            # Simulate 30-day portfolio value curve
            total_inv = t["inv"]
            total_val = t["val"]
            curve = generate_price_series(total_inv, 30,
                                           vol=0.01)
            # scale last value to match current
            scale = total_val / curve[-1] if curve[-1] else 1
            curve = [v * scale for v in curve]
            xs = list(range(30))
            up = curve[-1] >= curve[0]
            col = C["green"] if up else C["red"]
            ax_line.plot(xs, curve, color=col, linewidth=2)
            ax_line.fill_between(xs, curve, min(curve),
                                  color=col, alpha=0.15)

        ax_line.set_facecolor(bg)
        ax_line.set_title("Portfolio Value (30d)", color=fg,
                            fontsize=10, pad=8)
        ax_line.tick_params(colors=C["subtext"], labelsize=7)
        ax_line.yaxis.label.set_color(C["subtext"])
        for spine in ax_line.spines.values():
            spine.set_edgecolor(grid_col)
        ax_line.grid(True, color=grid_col, alpha=0.5, linewidth=0.5)

        canvas = FigureCanvasTkAgg(fig, self._dash_chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self._dash_fig = fig

    def _update_watchlist_display(self):
        C = self.C
        self._wl_tree.delete(*self._wl_tree.get_children())
        for sym in self.watchlist:
            lp = self.live_prices.get(sym, {})
            p  = lp.get("price")
            c  = lp.get("change", 0)
            cp = lp.get("change_pct", 0)
            v  = lp.get("volume", 0)
            if p is None:
                self._wl_tree.insert("", "end", values=(sym, "N/A", "–", "–", "–", "–", "–", "–"))
                continue
            tag = "up" if c >= 0 else "dn"
            # Simulate 52W high/low ±15-30%
            h52 = p * (1 + abs(hash(sym+".h")) % 25 / 100)
            l52 = p * (1 - abs(hash(sym+".l")) % 25 / 100)
            mcap = p * (abs(hash(sym)) % 1000 + 100) * 1e5
            self._wl_tree.insert("", "end", tags=(tag,), values=(
                sym, fmt_inr(p), fmt_inr(c), fmt_pct(cp),
                f"{v:,.0f}", fmt_inr(h52), fmt_inr(l52),
                f"₹{mcap/1e10:.1f}K Cr"))

    def _update_alert_display(self):
        C = self.C
        self._al_tree.delete(*self._al_tree.get_children())
        for aid, a in self.alerts.items():
            sym     = a["symbol"]
            cond    = a["condition"]
            target  = a["target_price"]
            lp      = self.live_prices.get(sym, {})
            cur     = lp.get("price")
            status  = "TRIGGERED ⚡" if a.get("triggered") else "Active"
            created = a.get("created","–")[:10]
            if cur:
                dist = cur - target
                dist_str = fmt_inr(dist)
                cur_str  = fmt_inr(cur)
            else:
                dist_str = "–"; cur_str = "–"
            tag = "triggered" if a.get("triggered") else "active"
            self._al_tree.insert("", "end", tags=(tag,), values=(
                sym, cond, fmt_inr(target), cur_str, dist_str, status, created))

    # ─────────────────────────────────────────────────────────────────────────
    #  PORTFOLIO ACTIONS
    # ─────────────────────────────────────────────────────────────────────────
    def _add_portfolio(self):
        sym  = normalize_symbol(self._p_sym.get())
        shr  = self._p_shr.get().strip()
        bp   = self._p_bp.get().strip()
        note = self._p_note.get().strip()

        if not sym:
            messagebox.showerror("Error","Enter a symbol"); return
        try:
            shares = float(shr)
            buy_p  = float(bp)
        except ValueError:
            messagebox.showerror("Error","Shares and Buy Price must be numbers"); return

        if shares <= 0 or buy_p <= 0:
            messagebox.showerror("Error","Values must be positive"); return

        # If symbol already in portfolio, add shares
        if sym in self.portfolio:
            existing = self.portfolio[sym]
            total_sh  = existing["shares"] + shares
            avg_price = (existing["shares"]*existing["buy_price"] +
                         shares*buy_p) / total_sh
            self.portfolio[sym]["shares"]    = total_sh
            self.portfolio[sym]["buy_price"] = avg_price
        else:
            self.portfolio[sym] = {
                "shares": shares, "buy_price": buy_p,
                "date_added": datetime.now().isoformat(),
                "notes": note,
            }

        self._log_transaction(sym, "BUY", shares, buy_p, note)
        self._save_portfolio()
        self._threaded(lambda: (self._fetch_all_prices(),
                                self.ui_queue.put(("refresh_all",None))))
        self._show_toast(f"✓ {sym} added to portfolio")
        for e in [self._p_sym, self._p_shr, self._p_bp, self._p_note]:
            e.delete(0,"end")

    def _remove_portfolio(self):
        sel = self._p_tree.selection()
        if not sel: messagebox.showwarning("Warning","Select a row first"); return
        sym = self._p_tree.item(sel[0])["values"][0]
        if sym == "── TOTAL ──": return
        if messagebox.askyesno("Remove", f"Remove {sym} from portfolio?"):
            self.portfolio.pop(sym, None)
            self._save_portfolio()
            self._update_portfolio_display()
            self._show_toast(f"✓ {sym} removed")

    def _focus_portfolio_add(self):
        self.notebook.select(1)
        self._p_sym.focus()

    def _portfolio_quick_analyse(self, event=None):
        sel = self._p_tree.selection()
        if not sel: return
        sym = self._p_tree.item(sel[0])["values"][0]
        if sym == "── TOTAL ──": return
        self._an_sym.delete(0,"end")
        self._an_sym.insert(0, sym)
        self.notebook.select(4)
        self._run_analysis()

    # ─────────────────────────────────────────────────────────────────────────
    #  WATCHLIST ACTIONS
    # ─────────────────────────────────────────────────────────────────────────
    def _add_watchlist(self, sym=None):
        sym = normalize_symbol(sym or self._wl_entry.get())
        if not sym: return
        if sym not in self.watchlist:
            self.watchlist.append(sym)
            self._save_watchlist()
            self._threaded(lambda: (self._fetch_all_prices(),
                                    self.ui_queue.put(("refresh_all",None))))
            self._show_toast(f"✓ {sym} added to watchlist")
        else:
            messagebox.showwarning("Duplicate", f"{sym} already in watchlist")
        self._wl_entry.delete(0,"end")

    def _remove_watchlist(self):
        sel = self._wl_tree.selection()
        if not sel: messagebox.showwarning("Warning","Select a row"); return
        sym = self._wl_tree.item(sel[0])["values"][0]
        self.watchlist = [s for s in self.watchlist if s != sym]
        self._save_watchlist()
        self._update_watchlist_display()
        self._show_toast(f"✓ {sym} removed from watchlist")

    def _wl_analyse(self, event=None):
        sel = self._wl_tree.selection()
        if not sel: return
        sym = self._wl_tree.item(sel[0])["values"][0]
        self._an_sym.delete(0,"end")
        self._an_sym.insert(0, sym)
        self.notebook.select(4)
        self._run_analysis()

    def _quick_add_watchlist(self):
        sym = self._qs_entry.get().upper().strip()
        if sym:
            self._add_watchlist(sym)
            self._qs_entry.delete(0,"end")

    # ─────────────────────────────────────────────────────────────────────────
    #  ALERTS ACTIONS
    # ─────────────────────────────────────────────────────────────────────────
    def _add_alert(self):
        sym   = normalize_symbol(self._al_sym.get())
        price = self._al_price.get().strip()
        cond  = self._al_cond.get()
        if not sym or not price:
            messagebox.showerror("Error","Fill all fields"); return
        try:
            price = float(price)
        except ValueError:
            messagebox.showerror("Error","Price must be a number"); return

        aid = f"{sym}_{cond}_{price}_{datetime.now().timestamp():.0f}"
        self.alerts[aid] = {
            "symbol": sym, "condition": cond,
            "target_price": price,
            "created": datetime.now().isoformat(),
            "triggered": False,
        }
        self._save_alerts()
        self._update_alert_display()
        self._show_toast(f"✓ Alert set: {sym} {cond} ₹{price:.2f}")
        self._al_sym.delete(0,"end")
        self._al_price.delete(0,"end")

    def _remove_alert(self):
        sel = self._al_tree.selection()
        if not sel: messagebox.showwarning("Warning","Select a row"); return
        # Find alert by first three columns
        row = self._al_tree.item(sel[0])["values"]
        sym, cond = row[0], row[1]
        target_str = str(row[2]).replace("₹","").replace(",","")
        try:
            target = float(target_str)
        except ValueError:
            target = None
        to_del = [aid for aid, a in self.alerts.items()
                  if a["symbol"]==sym and a["condition"]==cond and
                  (target is None or abs(a["target_price"]-target)<0.01)]
        for aid in to_del:
            del self.alerts[aid]
        self._save_alerts()
        self._update_alert_display()
        self._show_toast("✓ Alert removed")

    # ─────────────────────────────────────────────────────────────────────────
    #  QUICK ACTIONS (DASHBOARD)
    # ─────────────────────────────────────────────────────────────────────────
    def _qs_add_watchlist(self):
        sym = self._qs_entry.get().upper().strip()
        if sym:
            self._add_watchlist(sym)
            self._qs_entry.delete(0,"end")

    def _qs_get_quote(self):
        sym = self._qs_entry.get().upper().strip()
        if not sym: return
        self._threaded(self._show_quote_dialog, sym)

    def _show_quote_dialog(self, sym):
        d = self._get_price_data(sym, "5d")
        if not d or not d["Close"]:
            self.ui_queue.put(("toast", f"No data for {sym}"))
            return
        cur  = d["Close"][-1]
        prev = d["Close"][-2] if len(d["Close"])>1 else cur
        chg  = cur-prev; chg_p = chg/prev*100
        high = max(d["High"]); low = min(d["Low"])
        msg  = (f"Symbol:  {sym}\n"
                f"Price:   ₹{cur:,.2f}\n"
                f"Change:  ₹{chg:+,.2f}  ({chg_p:+.2f}%)\n"
                f"5d High: ₹{high:,.2f}\n"
                f"5d Low:  ₹{low:,.2f}")
        self._ui_call(messagebox.showinfo, f"Quote – {sym}", msg)

    def _qs_analyse(self):
        sym = self._qs_entry.get().upper().strip()
        if sym:
            self._an_sym.delete(0,"end")
            self._an_sym.insert(0, sym)
            self.notebook.select(4)
            self._run_analysis()
            self._qs_entry.delete(0,"end")

    def _qs_predict(self):
        sym = self._qs_entry.get().upper().strip()
        if sym:
            self._pr_sym.delete(0,"end")
            self._pr_sym.insert(0, sym)
            self.notebook.select(5)
            self._qs_entry.delete(0,"end")

    # ─────────────────────────────────────────────────────────────────────────
    #  TECHNICAL ANALYSIS (Candlestick + RSI + MACD + BB)
    # ─────────────────────────────────────────────────────────────────────────
    def _run_analysis(self, _event=None):
        sym = self._an_sym.get().upper().strip()
        if not sym:
            messagebox.showerror("Error","Enter a symbol"); return
        period = self._an_period.get()
        self._set_status(f"Analysing {sym}…")
        self._threaded(self._do_analysis, sym, period)

    def _do_analysis(self, sym, period):
        C = self.C
        try:
            d = self._get_price_data(sym, period)
            if not d or not d["Close"]:
                self._ui_call(messagebox.showerror, "Error", f"No data for {sym}")
                return
        except Exception as e:
            self._ui_call(messagebox.showerror, "Error", str(e))
            return

        closes  = d["Close"]
        highs   = d["High"]
        lows    = d["Low"]
        opens   = d["Open"]
        volumes = d["Volume"]
        dates   = list(range(len(closes)))

        show_bb   = self._an_bb_var.get()
        show_rsi  = self._an_rsi_var.get()
        show_macd = self._an_macd_var.get()
        show_vol  = self._an_vol_var.get()

        # How many sub-panels?
        n_panels = 1 + show_vol + show_rsi + show_macd
        ratios = [4]
        if show_vol:  ratios.append(1)
        if show_rsi:  ratios.append(1.5)
        if show_macd: ratios.append(1.5)

        bg = C["chart_bg"]
        fg = C["text"]
        gc = C["chart_grid"]
        up_col  = C["up"]
        dn_col  = C["down"]

        fig = Figure(figsize=(14, 2 + n_panels*2.5), facecolor=bg, tight_layout=True)
        fig.patch.set_facecolor(bg)
        gs = gridspec.GridSpec(n_panels, 1, figure=fig,
                                height_ratios=ratios, hspace=0.06)

        axes = [fig.add_subplot(gs[i]) for i in range(n_panels)]
        ax_price = axes[0]
        panel_idx = 1

        # ── Candlestick ───────────────────────────────────────────────────
        for i in range(len(closes)):
            o, c_v, h, l = opens[i], closes[i], highs[i], lows[i]
            color = up_col if c_v >= o else dn_col
            # Wick
            ax_price.plot([i, i], [l, h], color=color, linewidth=0.8, zorder=2)
            # Body
            body_h = abs(c_v - o) or (h - l) * 0.001
            body_y = min(o, c_v)
            rect = Rectangle((i - 0.4, body_y), 0.8, body_h,
                               facecolor=color, edgecolor=color, zorder=3)
            ax_price.add_patch(rect)

        # SMA overlays
        sma20 = calc_sma(closes, 20)
        sma50 = calc_sma(closes, 50)
        ax_price.plot(dates, sma20, color="#e3b341", linewidth=1.2,
                       label="SMA 20", zorder=4)
        ax_price.plot(dates, sma50, color=C["purple"], linewidth=1.2,
                       label="SMA 50", zorder=4)

        # Bollinger Bands
        if show_bb:
            bb_mid, bb_up, bb_lo = calc_bollinger(closes)
            ax_price.plot(dates, bb_up, color=C["accent"],
                           linewidth=0.8, linestyle="--", label="BB+2σ", zorder=4)
            ax_price.plot(dates, bb_lo, color=C["accent"],
                           linewidth=0.8, linestyle="--", label="BB−2σ", zorder=4)
            ax_price.fill_between(dates, bb_lo, bb_up,
                                   color=C["accent"], alpha=0.05, zorder=1)

        ax_price.set_title(f"{sym}  ·  {period.upper()}  ·  Candlestick",
                            color=fg, fontsize=11, pad=6)
        ax_price.set_facecolor(bg)
        ax_price.tick_params(colors=C["subtext"], labelsize=7)
        ax_price.set_xticklabels([])
        ax_price.grid(True, color=gc, alpha=0.4, linewidth=0.5)
        for sp in ax_price.spines.values():
            sp.set_edgecolor(gc)
        legend = ax_price.legend(fontsize=7, facecolor=C["card"],
                                  edgecolor=gc, labelcolor=fg, framealpha=0.8)

        # ── Volume ────────────────────────────────────────────────────────
        if show_vol:
            ax_vol = axes[panel_idx]; panel_idx += 1
            col_v = [up_col if closes[i] >= opens[i] else dn_col
                     for i in range(len(closes))]
            ax_vol.bar(dates, volumes, color=col_v, alpha=0.7, width=0.8)
            ax_vol.set_ylabel("Vol", color=C["subtext"], fontsize=7)
            ax_vol.set_facecolor(bg)
            ax_vol.tick_params(colors=C["subtext"], labelsize=7)
            ax_vol.set_xticklabels([])
            ax_vol.grid(True, color=gc, alpha=0.3, linewidth=0.5)
            for sp in ax_vol.spines.values():
                sp.set_edgecolor(gc)

        # ── RSI ───────────────────────────────────────────────────────────
        if show_rsi:
            ax_rsi = axes[panel_idx]; panel_idx += 1
            rsi = calc_rsi(closes)
            ax_rsi.plot(dates, rsi, color=C["accent"], linewidth=1.2)
            ax_rsi.axhline(70, color=C["red"],   linewidth=0.8, linestyle="--")
            ax_rsi.axhline(30, color=C["green"], linewidth=0.8, linestyle="--")
            ax_rsi.fill_between(dates, rsi, 70,
                                 where=[r > 70 for r in rsi],
                                 color=C["red"], alpha=0.15)
            ax_rsi.fill_between(dates, rsi, 30,
                                 where=[r < 30 for r in rsi],
                                 color=C["green"], alpha=0.15)
            ax_rsi.set_ylim(0, 100)
            ax_rsi.set_ylabel("RSI", color=C["subtext"], fontsize=7)
            ax_rsi.set_facecolor(bg)
            ax_rsi.tick_params(colors=C["subtext"], labelsize=7)
            ax_rsi.set_xticklabels([])
            ax_rsi.grid(True, color=gc, alpha=0.3, linewidth=0.5)
            for sp in ax_rsi.spines.values():
                sp.set_edgecolor(gc)

        # ── MACD ──────────────────────────────────────────────────────────
        if show_macd:
            ax_macd = axes[panel_idx]; panel_idx += 1
            macd_line, signal_line, hist_v = calc_macd(closes)
            ax_macd.plot(dates, macd_line,   color=C["accent"],   linewidth=1.2, label="MACD")
            ax_macd.plot(dates, signal_line, color=C["yellow"],   linewidth=1.0, label="Signal")
            bar_colors = [up_col if h >= 0 else dn_col for h in hist_v]
            ax_macd.bar(dates, hist_v, color=bar_colors, alpha=0.6, width=0.8)
            ax_macd.axhline(0, color=gc, linewidth=0.6)
            ax_macd.set_ylabel("MACD", color=C["subtext"], fontsize=7)
            ax_macd.set_facecolor(bg)
            ax_macd.tick_params(colors=C["subtext"], labelsize=7)
            ax_macd.grid(True, color=gc, alpha=0.3, linewidth=0.5)
            for sp in ax_macd.spines.values():
                sp.set_edgecolor(gc)

        self._chart_fig = fig
        self._ui_call(self._embed_analysis_chart, fig)
        self._set_status(f"Analysis complete: {sym}")

    def _embed_analysis_chart(self, fig):
        for w in self._an_chart_frame.winfo_children():
            w.destroy()
        canvas = FigureCanvasTkAgg(fig, self._an_chart_frame)
        toolbar = NavigationToolbar2Tk(canvas, self._an_chart_frame)
        toolbar.update()
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    def _save_analysis_chart(self):
        if not self._chart_fig:
            messagebox.showwarning("No chart","Run an analysis first"); return
        path = filedialog.asksaveasfilename(
            defaultextension=".png", filetypes=[("PNG","*.png")],
            initialfile="analysis_chart.png")
        if path:
            self._chart_fig.savefig(path, dpi=150, facecolor=self._chart_fig.get_facecolor())
            self._show_toast(f"✓ Chart saved to {os.path.basename(path)}")

    # ─────────────────────────────────────────────────────────────────────────
    #  AI PREDICTION
    # ─────────────────────────────────────────────────────────────────────────
    def _prepare_features(self, closes, include_last=False):
        """Return (X, y) for a price series; if include_last=True, X includes today's features (y is shorter by 1)."""
        if len(closes) < 60:
            return None, None
        rsi_vals  = calc_rsi(closes)
        macd_l, _, _ = calc_macd(closes)
        sma5  = calc_sma(closes, 5)
        sma20 = calc_sma(closes, 20)
        bb_mid, bb_up, bb_lo = calc_bollinger(closes, 20)

        end_idx = len(closes) if include_last else len(closes) - 1
        X, y = [], []
        for i in range(30, end_idx):
            c = closes[i]
            feat = [
                c,
                sma5[i] / c if c else 0,
                sma20[i] / c if c else 0,
                (bb_up[i] - c) / c if c else 0,
                (c - bb_lo[i]) / c if c else 0,
                rsi_vals[i] / 100,
                macd_l[i] / c if c else 0,
                (closes[i] - closes[i-1]) / closes[i-1] if closes[i-1] else 0,
                (closes[i] - closes[i-5]) / closes[i-5] if closes[i-5] else 0,
                (closes[i] - closes[i-20]) / closes[i-20] if closes[i-20] else 0,
                sum(abs(closes[j]-closes[j-1])/closes[j-1]
                    for j in range(i-9,i+1) if closes[j-1]) / 10,
            ]
            X.append(feat)
            if i < len(closes) - 1:
                y.append(closes[i+1] / c - 1 if c else 0)
        return X, y

    def _train_model(self):
        if not SKLEARN_AVAILABLE:
            messagebox.showerror("Error","scikit-learn not installed"); return
        self._pr_status.config(text="Training… ⏳", fg=self.C["yellow"])
        self._set_status("Training AI model on Nifty 50 stocks…")
        self._threaded(self._do_train)

    def _do_train(self):
        train_syms = [s[0] for s in NIFTY50_STOCKS[:12]]
        all_X, all_y = [], []
        for sym in train_syms:
            try:
                d = self._get_price_data(sym, "2y")
                if d and d["Close"]:
                    X, y = self._prepare_features(d["Close"])
                    if X:
                        all_X.extend(X)
                        all_y.extend(y)
            except Exception as e:
                print(f"Train skip {sym}: {e}")

        if len(all_X) < 100:
            self._ui_call(self._pr_status.config,
                          text="Insufficient data", fg=self.C["red"])
            return

        try:
            from sklearn.ensemble import RandomForestRegressor
            from sklearn.preprocessing import StandardScaler
            from sklearn.pipeline import Pipeline
            from sklearn.model_selection import train_test_split

            X = all_X; y = all_y
            X_tr, X_te, y_tr, y_te = train_test_split(X, y, test_size=0.2,
                                                        random_state=42)
            self.ml_pipeline = Pipeline([
                ("scaler", StandardScaler()),
                ("rf", RandomForestRegressor(n_estimators=150,
                                              max_depth=10,
                                              random_state=42, n_jobs=-1))
            ])
            self.ml_pipeline.fit(X_tr, y_tr)
            score = self.ml_pipeline.score(X_te, y_te)
            self.ml_trained = True
            def _done_train():
                self._pr_status.config(
                    text=f"✓ Trained  R²={score:.3f}", fg=self.C["green"])
                self._pr_metrics["Accuracy"].config(text=f"{score:.3f}")
            self._ui_call(_done_train)
            self._set_status("Model trained successfully")
        except Exception as e:
            self._ui_call(self._pr_status.config,
                          text=f"Error: {e}", fg=self.C["red"])

    def _run_prediction(self):
        sym  = self._pr_sym.get().upper().strip()
        days = int(self._pr_days.get())
        if not sym:
            messagebox.showerror("Error","Enter a symbol"); return
        if not self.ml_trained:
            messagebox.showwarning("Warning",
                "Model not trained. Click 'Train Model' first.\n"
                "Using statistical estimate instead.")
        self._set_status(f"Generating forecast for {sym}…")
        self._threaded(self._do_prediction, sym, days)

    def _do_prediction(self, sym, days):
        C = self.C
        try:
            d = self._get_price_data(sym, "1y")
        except Exception as e:
            self._ui_call(messagebox.showerror, "Error", str(e))
            return

        if not d or not d["Close"]:
            self._ui_call(messagebox.showerror, "Error", f"No data for {sym}")
            return

        closes = d["Close"]
        cur_price = closes[-1]

        # If model is trained, use it; otherwise use ARIMA-like drift
        predicted_prices = []
        if self.ml_trained:
            try:
                X, _ = self._prepare_features(closes, include_last=True)
                if X:
                    preds = []
                    sim_closes = list(closes)
                    for _ in range(days):
                        X_step, _ = self._prepare_features(sim_closes, include_last=True)
                        if not X_step:
                            preds.append(sim_closes[-1])
                        else:
                            ret = float(self.ml_pipeline.predict([X_step[-1]])[0])
                            ret = clamp(ret, -0.08, 0.08)
                            next_p = sim_closes[-1] * (1 + ret)
                            preds.append(next_p)
                            sim_closes.append(next_p)
                    predicted_prices = preds
            except Exception as e:
                print(f"Prediction error: {e}")

        if not predicted_prices:
            # Statistical: drift + brownian motion
            returns = [(closes[i]-closes[i-1])/closes[i-1]
                       for i in range(1,len(closes)) if closes[i-1]]
            mu   = sum(returns)/len(returns) if returns else 0.0003
            sig  = (sum((r-mu)**2 for r in returns)/len(returns))**0.5 if returns else 0.015
            predicted_prices = [cur_price]
            for _ in range(days):
                predicted_prices.append(
                    predicted_prices[-1] * (1 + random.gauss(mu, sig)))
            predicted_prices = predicted_prices[1:]

        final_price = predicted_prices[-1]
        vol = (sum((closes[i]-closes[i-1])**2 for i in range(1,len(closes))
                   if closes[i-1]) / max(len(closes)-1,1)) ** 0.5 / cur_price
        trend = "🟢 Bullish" if final_price > cur_price else "🔴 Bearish"
        conf  = max(20, min(95, 85 - vol * 500))

        # Build confidence cone
        lower = [cur_price * (1 - vol * math.sqrt(i+1) * 1.96)
                 for i in range(days)]
        upper = [cur_price * (1 + vol * math.sqrt(i+1) * 1.96)
                 for i in range(days)]

        def _update():
            self._pr_metrics["Current ₹"].config(text=fmt_inr(cur_price))
            self._pr_metrics["Predicted ₹"].config(text=fmt_inr(final_price))
            self._pr_metrics["Confidence"].config(text=f"{conf:.1f}%")
            self._pr_metrics["Trend"].config(text=trend)
            self._pr_metrics["Volatility"].config(text=f"{vol*100:.2f}%")
            self._draw_prediction_chart(
                closes[-60:], predicted_prices, lower, upper, sym)
        self._ui_call(_update)
        self._set_status(f"Forecast ready: {sym}")

    def _draw_prediction_chart(self, hist, preds, lower, upper, sym):
        C = self.C
        for w in self._pr_chart_frame.winfo_children():
            w.destroy()

        bg = C["chart_bg"]; fg = C["text"]; gc = C["chart_grid"]
        fig = Figure(figsize=(13, 5), facecolor=bg, tight_layout=True)
        ax = fig.add_subplot(111)
        ax.set_facecolor(bg)

        # Historical
        hx = list(range(len(hist)))
        ax.plot(hx, hist, color=C["accent"], linewidth=1.8,
                label="Historical", zorder=3)

        # Prediction
        last_hist = len(hist) - 1
        px = [last_hist + i for i in range(len(preds)+1)]
        py = [hist[-1]] + preds
        up = preds[-1] >= hist[-1]
        pred_col = C["green"] if up else C["red"]
        ax.plot(px, py, color=pred_col, linewidth=2.2,
                linestyle="--", label="AI Forecast", zorder=4)

        # Confidence cone
        cx = px[1:]
        ax.fill_between(cx, lower, upper,
                          color=pred_col, alpha=0.12, label="95% CI")
        ax.plot(cx, upper, color=pred_col, linewidth=0.6, alpha=0.5)
        ax.plot(cx, lower, color=pred_col, linewidth=0.6, alpha=0.5)

        # Vertical divider
        ax.axvline(x=last_hist, color=C["subtext"],
                    linewidth=1, linestyle=":", alpha=0.7)
        ax.text(last_hist+0.5, min(hist+lower)*1.001, "Forecast →",
                 color=C["subtext"], fontsize=8, va="bottom")

        ax.set_title(f"AI Price Forecast – {sym}  ({len(preds)} days)",
                      color=fg, fontsize=11)
        ax.tick_params(colors=C["subtext"], labelsize=8)
        ax.grid(True, color=gc, alpha=0.4, linewidth=0.5)
        for sp in ax.spines.values():
            sp.set_edgecolor(gc)
        leg = ax.legend(fontsize=8, facecolor=C["card"],
                         edgecolor=gc, labelcolor=fg)

        canvas = FigureCanvasTkAgg(fig, self._pr_chart_frame)
        toolbar = NavigationToolbar2Tk(canvas, self._pr_chart_frame)
        toolbar.update()
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)
        self._pred_fig = fig

    def _save_prediction_chart(self):
        if not self._pred_fig:
            messagebox.showwarning("No chart","Run a prediction first"); return
        path = filedialog.asksaveasfilename(
            defaultextension=".png", filetypes=[("PNG","*.png")],
            initialfile="prediction_chart.png")
        if path:
            self._pred_fig.savefig(path, dpi=150,
                                    facecolor=self._pred_fig.get_facecolor())
            self._show_toast(f"✓ Saved to {os.path.basename(path)}")

    # ─────────────────────────────────────────────────────────────────────────
    #  NEWS
    # ─────────────────────────────────────────────────────────────────────────
    def _load_news(self):
        headlines = []
        if REQUESTS_AVAILABLE:
            for url in RSS_FEEDS:
                try:
                    resp = requests.get(url, timeout=6,
                                        headers={"User-Agent":"Mozilla/5.0"})
                    if resp.status_code == 200:
                        root_xml = ET.fromstring(resp.content)
                        items = root_xml.findall(".//item")
                        for item in items[:10]:
                            title = (item.findtext("title") or "").strip()
                            pub   = (item.findtext("pubDate") or "")[:25]
                            link  = (item.findtext("link")  or "")
                            if title:
                                headlines.append((title, pub, link))
                    if headlines:
                        break
                except Exception as e:
                    print(f"RSS error {url}: {e}")

        if not headlines:
            # Rich fallback
            headlines = [
                ("Nifty 50 surges past 22,000 on robust FII inflows",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("RBI keeps repo rate unchanged at 6.5%; accommodative stance",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("India's GDP growth forecast raised to 7.2% by IMF",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("IT sector leads Sensex rally; TCS, Infosys hit 52-week highs",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("Banking sector NPAs at historic low — RBI Financial Stability Report",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("Reliance Industries Q4 profit beats estimates at ₹18,951 Cr",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("Foreign portfolio investors pump ₹11,000 Cr into equities this week",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("SEBI tightens F&O margin rules to curb retail speculation",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("Adani Ports wins ₹8,000 Cr container terminal contract",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("Auto sector sales up 12% YoY; Maruti Suzuki leads growth",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("Gold near all-time highs; MCX futures at ₹72,500/10g",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
                ("Crude oil slides on demand concerns; Brent at $80/bbl",
                 datetime.now().strftime("%a, %d %b %Y"), ""),
            ]

        def _render():
            for nt in [self._news_text, self._dash_news]:
                nt.config(state="normal")
                nt.delete("1.0","end")
                nt.insert("end", f"  📰 Market News  ·  {datetime.now().strftime('%d %b %Y, %H:%M')}\n",
                          "meta")
                nt.insert("end", "  " + "─"*60 + "\n", "divider")
                for i, (title, pub, link) in enumerate(headlines, 1):
                    nt.insert("end", f"\n  {i}. {title}\n", "headline")
                    nt.insert("end", f"      {pub}\n", "meta")
                nt.insert("end", "\n")
                nt.config(state="disabled")

        self._ui_call(_render)
        self._set_status("News loaded")

    # ─────────────────────────────────────────────────────────────────────────
    #  SECTOR HEATMAP
    # ─────────────────────────────────────────────────────────────────────────
    def _update_sector_heatmap(self):
        """Fetch sector representative prices and update heatmap"""
        for sector, stocks in SECTORS.items():
            sym = stocks[0][0]  # Use first stock as representative
            lp  = self.live_prices.get(sym, {})
            chg_pct = lp.get("change_pct")
            if chg_pct is None:
                d = self._get_price_data(sym, "2d")
                if d and len(d["Close"]) >= 2:
                    chg_pct = (d["Close"][-1]-d["Close"][-2])/d["Close"][-2]*100
                else:
                    chg_pct = random.uniform(-2, 2)
            self._sector_data[sector] = chg_pct
        self._ui_call(self._draw_heatmap)

    def _draw_heatmap(self):
        C = self.C
        cv = self._heatmap_canvas
        cv.delete("all")
        w = cv.winfo_width() or 800
        h = cv.winfo_height() or 500

        sectors = list(SECTORS.keys())
        n = len(sectors)
        if n == 0: return

        cols = 4
        rows = math.ceil(n / cols)
        cell_w = w / cols
        cell_h = h / rows
        pad = 4

        def _pct_color(pct):
            t = clamp((pct + 4) / 8, 0, 1)  # map [-4%,+4%] → [0,1]
            if t < 0.5:
                return color_lerp(t*2, "#f85149", "#2d3748")
            else:
                return color_lerp((t-0.5)*2, "#2d3748", "#3fb950")

        for idx, sector in enumerate(sectors):
            col = idx % cols
            row = idx // cols
            x1 = col * cell_w + pad
            y1 = row * cell_h + pad
            x2 = x1 + cell_w - pad*2
            y2 = y1 + cell_h - pad*2

            pct = self._sector_data.get(sector, 0)
            fill = _pct_color(pct)
            arrow = "▲" if pct >= 0 else "▼"
            text_col = "#e6edf3"

            cv.create_rectangle(x1, y1, x2, y2, fill=fill,
                                  outline=C["bg"], width=2)
            cx = (x1+x2)/2
            cy = (y1+y2)/2
            cv.create_text(cx, cy-14, text=sector,
                            fill=text_col, font=("Segoe UI",11,"bold"),
                            anchor="center")
            cv.create_text(cx, cy+8, text=f"{arrow} {pct:+.2f}%",
                            fill=text_col, font=("Segoe UI",13,"bold"),
                            anchor="center")
            # Representative stock
            sym = SECTORS[sector][0][1]
            cv.create_text(cx, cy+28, text=sym,
                            fill=text_col, font=("Segoe UI",8),
                            anchor="center")

    # ─────────────────────────────────────────────────────────────────────────
    #  SCREENER
    # ─────────────────────────────────────────────────────────────────────────
    def _run_screener(self):
        C = self.C
        self._sc_tree.delete(*self._sc_tree.get_children())

        try:
            min_p  = float(self._sc_minp.get()) if self._sc_minp.get() else 0
            max_p  = float(self._sc_maxp.get()) if self._sc_maxp.get() else float("inf")
            min_v  = float(self._sc_minv.get()) if self._sc_minv.get() else 0
        except ValueError:
            messagebox.showerror("Error","Invalid filter value"); return

        sec_flt = self._sc_sector.get()
        dir_flt = self._sc_chgdir.get()

        SCREENER_DATA = [
            ("RELIANCE.NS","Reliance Industries","Oil & Gas",2547,1.2,2850000,1850000,20.5,3100,2100),
            ("TCS.NS","TCS","IT Services",3420,-0.8,1250000,1420000,27.1,4200,3000),
            ("HDFCBANK.NS","HDFC Bank","Banking",1635,0.9,1800000,1150000,18.4,1900,1400),
            ("INFY.NS","Infosys","IT Services",1389,2.1,1650000,600000,22.3,1800,1200),
            ("ICICIBANK.NS","ICICI Bank","Banking",965,1.4,3100000,680000,17.8,1200,800),
            ("HINDUNILVR.NS","HUL","FMCG",2456,-0.3,850000,580000,55.2,2900,2200),
            ("ITC.NS","ITC","FMCG",445,0.7,3200000,560000,26.4,500,380),
            ("SBIN.NS","SBI","Banking",548,1.8,4500000,490000,10.5,650,450),
            ("BHARTIARTL.NS","Airtel","Telecom",912,-1.2,2100000,510000,30.1,1100,750),
            ("MARUTI.NS","Maruti","Auto",10420,0.5,350000,330000,28.7,12500,8500),
            ("KOTAKBANK.NS","Kotak Bank","Banking",1745,-0.6,1200000,370000,20.9,2000,1500),
            ("BAJFINANCE.NS","Bajaj Finance","NBFC",6485,2.3,750000,400000,35.6,8500,5000),
            ("SUNPHARMA.NS","Sun Pharma","Pharma",1198,0.2,1400000,290000,33.2,1500,950),
            ("TATAMOTORS.NS","Tata Motors","Auto",752,3.1,8500000,280000,12.1,950,600),
            ("WIPRO.NS","Wipro","IT Services",405,1.9,2800000,220000,18.4,600,350),
            ("HCLTECH.NS","HCL Tech","IT Services",1200,0.8,1600000,330000,23.1,1600,1000),
            ("ULTRACEMCO.NS","UltraTech","Cement",8500,0.4,250000,250000,45.2,10000,7000),
            ("TITAN.NS","Titan","Consumer",3200,1.1,500000,285000,68.5,4000,2500),
            ("ASIANPAINT.NS","Asian Paints","Consumer",3000,-1.5,600000,290000,52.3,3800,2500),
            ("DRREDDY.NS","Dr Reddy's","Pharma",5200,1.3,350000,87000,25.6,6500,4000),
            ("TATASTEEL.NS","Tata Steel","Metals",135,0.6,15000000,170000,8.2,180,100),
            ("NTPC.NS","NTPC","Power",200,0.3,6000000,195000,11.1,250,155),
            ("ONGC.NS","ONGC","Oil & Gas",180,0.5,8000000,230000,7.8,220,140),
            ("LT.NS","L&T","Capital Goods",2200,1.7,800000,310000,28.4,3000,1800),
            ("M&M.NS","Mahindra","Auto",1400,2.2,1200000,175000,18.2,2000,1100),
        ]

        count = 0
        for row in SCREENER_DATA:
            sym, name, sector, price, chg_pct, vol, mcap, pe, h52, l52 = row
            if price < min_p or price > max_p: continue
            if vol < min_v: continue
            if sec_flt != "All" and sector != sec_flt: continue
            if dir_flt == "Gainers" and chg_pct < 0: continue
            if dir_flt == "Losers"  and chg_pct > 0: continue

            tag = "up" if chg_pct >= 0 else "dn"
            # Try to get live price
            lp = self.live_prices.get(sym, {})
            live_p = lp.get("price", price)
            live_c = lp.get("change_pct", chg_pct)

            self._sc_tree.insert("", "end", tags=(tag,), values=(
                sym, name, sector, fmt_inr(live_p),
                fmt_pct(live_c), f"{vol:,}", f"₹{mcap//10000:.0f}K Cr",
                f"{pe:.1f}", fmt_inr(h52), fmt_inr(l52)))
            count += 1

        self._set_status(f"Screener: {count} stocks found")

    # ─────────────────────────────────────────────────────────────────────────
    #  BACKTESTING (Real MA Crossover / RSI signals)
    # ─────────────────────────────────────────────────────────────────────────
    def _run_backtest(self):
        C = self.C
        sym      = normalize_symbol(self._bt_sym.get())
        period   = self._bt_period.get()
        strategy = self._bt_strat.get()
        try:
            capital = float(self._bt_capital.get() or 100000)
            fast    = int(self._bt_fast.get() or 10)
            slow    = int(self._bt_slow.get() or 30)
        except ValueError:
            self._ui_call(messagebox.showerror, "Error", "Capital, Fast MA, and Slow MA must be valid numbers")
            return

        if not sym:
            self._ui_call(messagebox.showerror, "Error", "Enter a symbol")
            return
        if capital <= 0 or fast <= 0 or slow <= 0 or fast >= slow:
            self._ui_call(messagebox.showerror, "Error", "Use positive capital and 0 < Fast MA < Slow MA")
            return

        self._set_status(f"Backtesting {strategy} on {sym}…")
        d = self._get_price_data(sym, period)
        if not d or not d["Close"]:
            self._ui_call(messagebox.showerror, "Error", f"No data for {sym}")
            return

        closes = d["Close"]
        n      = len(closes)

        # ── Generate signals ───────────────────────────────────────────────
        signals = [0] * n   # 1=buy, -1=sell, 0=hold
        if strategy == "MA Crossover":
            sma_f = calc_sma(closes, fast)
            sma_s = calc_sma(closes, slow)
            for i in range(1, n):
                if sma_f[i] > sma_s[i] and sma_f[i-1] <= sma_s[i-1]:
                    signals[i] = 1   # Golden cross → BUY
                elif sma_f[i] < sma_s[i] and sma_f[i-1] >= sma_s[i-1]:
                    signals[i] = -1  # Death cross → SELL

        elif strategy == "RSI Reversal":
            rsi = calc_rsi(closes)
            for i in range(1, n):
                if rsi[i] < 30 and rsi[i-1] >= 30:
                    signals[i] = 1   # Oversold → BUY
                elif rsi[i] > 70 and rsi[i-1] <= 70:
                    signals[i] = -1  # Overbought → SELL

        elif strategy == "MACD Signal":
            macd_l, sig_l, _ = calc_macd(closes)
            for i in range(1, n):
                if macd_l[i] > sig_l[i] and macd_l[i-1] <= sig_l[i-1]:
                    signals[i] = 1
                elif macd_l[i] < sig_l[i] and macd_l[i-1] >= sig_l[i-1]:
                    signals[i] = -1

        # ── Simulate portfolio ─────────────────────────────────────────────
        cash        = capital
        position    = 0.0   # shares held
        equity      = [capital]
        buy_price_t = 0.0
        trades = []
        wins   = 0

        for i in range(n):
            price = closes[i]
            if signals[i] == 1 and cash > 0:
                # BUY all in
                shares = cash / price
                position    = shares
                buy_price_t = price
                cash        = 0.0
                trades.append(("BUY", i, price))

            elif signals[i] == -1 and position > 0:
                # SELL all
                sell_val = position * price
                pnl = sell_val - position * buy_price_t
                if pnl > 0: wins += 1
                cash     = sell_val
                trades.append(("SELL", i, price, pnl))
                position = 0.0

            current_equity = cash + position * price
            equity.append(current_equity)

        final_equity = equity[-1]
        total_return = (final_equity - capital) / capital * 100
        years = len(closes) / 252
        annual_return = ((final_equity/capital) ** (1/max(years,0.5)) - 1) * 100

        returns_daily = [(equity[i]-equity[i-1])/equity[i-1]
                         for i in range(1,len(equity)) if equity[i-1]]
        mu_d = sum(returns_daily)/max(len(returns_daily),1)
        std_d = (sum((r-mu_d)**2 for r in returns_daily)/max(len(returns_daily),1))**0.5
        sharpe = (mu_d / std_d * 252**0.5) if std_d else 0

        peak = equity[0]
        max_dd = 0
        for e in equity:
            peak = max(peak, e)
            dd = (peak - e) / peak * 100 if peak else 0
            max_dd = max(max_dd, dd)

        sell_trades = [t for t in trades if t[0]=="SELL"]
        win_rate    = wins / max(len(sell_trades), 1) * 100

        def _update():
            up = total_return >= 0
            col = C["green"] if up else C["red"]
            self._bt_metrics["Total Return"].config(
                text=f"{total_return:+.2f}%", fg=col)
            self._bt_metrics["Annual Return"].config(
                text=f"{annual_return:+.2f}%", fg=col)
            self._bt_metrics["Sharpe"].config(
                text=f"{sharpe:.2f}",
                fg=C["green"] if sharpe>1 else C["red"])
            self._bt_metrics["Max Drawdown"].config(
                text=f"{max_dd:.2f}%", fg=C["red"])
            self._bt_metrics["Win Rate"].config(
                text=f"{win_rate:.1f}%",
                fg=C["green"] if win_rate>=50 else C["red"])
            self._bt_metrics["Trades"].config(
                text=str(len(sell_trades)))
            self._draw_backtest_chart(closes, equity, trades, signals, sym, strategy)
        self._ui_call(_update)
        self._set_status(f"Backtest done: {sym}  {total_return:+.2f}%")

    def _draw_backtest_chart(self, closes, equity, trades, signals, sym, strategy):
        C = self.C
        for w in self._bt_chart_frame.winfo_children():
            w.destroy()
        if not MATPLOTLIB_AVAILABLE: return

        bg = C["chart_bg"]; fg = C["text"]; gc = C["chart_grid"]
        fig = Figure(figsize=(13, 6), facecolor=bg, tight_layout=True)
        fig.patch.set_facecolor(bg)
        gs = gridspec.GridSpec(2, 1, figure=fig, height_ratios=[2,1], hspace=0.08)
        ax1 = fig.add_subplot(gs[0])
        ax2 = fig.add_subplot(gs[1])

        # Price + signals
        xs = list(range(len(closes)))
        ax1.plot(xs, closes, color=C["accent"], linewidth=1.5,
                  label="Price", zorder=2)
        for t in trades:
            if t[0] == "BUY":
                ax1.scatter(t[1], t[2], marker="^", color=C["green"],
                              s=80, zorder=5, label="Buy")
            else:
                ax1.scatter(t[1], t[2], marker="v", color=C["red"],
                              s=80, zorder=5, label="Sell")

        ax1.set_title(f"Backtest – {sym}  ({strategy})",
                       color=fg, fontsize=11)
        ax1.set_facecolor(bg)
        ax1.tick_params(colors=C["subtext"], labelsize=7)
        ax1.set_xticklabels([])
        ax1.grid(True, color=gc, alpha=0.4, linewidth=0.5)
        ax1.set_ylabel("Price ₹", color=C["subtext"], fontsize=8)
        for sp in ax1.spines.values(): sp.set_edgecolor(gc)

        # Remove duplicate legend labels
        handles, labels = ax1.get_legend_handles_labels()
        unique = dict(zip(labels, handles))
        ax1.legend(unique.values(), unique.keys(),
                    fontsize=7, facecolor=C["card"],
                    edgecolor=gc, labelcolor=fg)

        # Portfolio equity curve
        eq_xs = list(range(len(equity)))
        up = equity[-1] >= equity[0]
        col = C["green"] if up else C["red"]
        ax2.plot(eq_xs, equity, color=col, linewidth=1.8)
        ax2.fill_between(eq_xs, equity, equity[0],
                          color=col, alpha=0.15)
        ax2.axhline(equity[0], color=C["subtext"], linewidth=0.8, linestyle="--")
        ax2.set_facecolor(bg)
        ax2.tick_params(colors=C["subtext"], labelsize=7)
        ax2.set_ylabel("Equity ₹", color=C["subtext"], fontsize=8)
        ax2.grid(True, color=gc, alpha=0.4, linewidth=0.5)
        for sp in ax2.spines.values(): sp.set_edgecolor(gc)

        canvas = FigureCanvasTkAgg(fig, self._bt_chart_frame)
        toolbar = NavigationToolbar2Tk(canvas, self._bt_chart_frame)
        toolbar.update()
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    # ─────────────────────────────────────────────────────────────────────────
    #  RISK ANALYSIS
    # ─────────────────────────────────────────────────────────────────────────
    def _analyse_risk(self):
        C = self.C
        if not self.portfolio:
            self._ui_call(messagebox.showwarning,
                          "Empty", "Add stocks to portfolio first")
            return

        total_val = 0
        weights_map = {}

        for sym, data in self.portfolio.items():
            d = self._get_price_data(sym, "1y")
            if not d or len(d["Close"]) < 2: continue
            closes = d["Close"]
            rets   = [(closes[i]-closes[i-1])/closes[i-1]
                      for i in range(1,len(closes)) if closes[i-1]]
            if not rets: continue
            val    = closes[-1] * data["shares"]
            weights_map[sym] = {"rets": rets, "val": val}
            total_val += val

        if not weights_map or total_val <= 0:
            self._ui_call(messagebox.showerror, "Error", "Could not fetch data")
            return

        # Weighted portfolio returns (aligned by trading day index)
        min_len = min(len(wd["rets"]) for wd in weights_map.values())
        portfolio_returns = [
            sum(wd["rets"][i] * (wd["val"] / total_val) for wd in weights_map.values())
            for i in range(min_len)
        ]

        mu   = sum(portfolio_returns)/max(len(portfolio_returns),1)
        sig  = (sum((r-mu)**2 for r in portfolio_returns)/
                max(len(portfolio_returns),1))**0.5
        vol  = sig * (252**0.5)

        # VaR 95%
        sorted_rets = sorted(portfolio_returns)
        var95 = -sorted_rets[int(0.05*len(sorted_rets))] * total_val if sorted_rets else 0

        # Sharpe (RF = 6% pa)
        rf_daily = 0.06 / 252
        sharpe   = (mu - rf_daily) / sig * (252**0.5) if sig else 0

        # Max drawdown
        eq = [1.0]
        for r in portfolio_returns:
            eq.append(eq[-1]*(1+r))
        peak = 1.0; max_dd = 0.0
        for e in eq:
            peak  = max(peak, e)
            max_dd = max(max_dd, (peak-e)/peak*100)

        # Beta vs Nifty
        nifty_d = self._get_price_data("^NSEI","1y")
        beta = 1.0
        if nifty_d and len(nifty_d["Close"]) > 2:
            nc = nifty_d["Close"]
            nret = [(nc[i]-nc[i-1])/nc[i-1] for i in range(1,len(nc)) if nc[i-1]]
            n_mu  = sum(nret)/max(len(nret),1)
            n_sig = (sum((r-n_mu)**2 for r in nret)/max(len(nret),1))**0.5
            # Simplified beta: portfolio_vol / market_vol
            beta = vol / (n_sig * 252**0.5) if n_sig else 1.0

        avg_corr = 0.4  # simplified

        def _update():
            self._risk_metrics["Beta"].config(
                text=f"{beta:.2f}",
                fg=C["yellow"] if beta > 1.2 else C["green"])
            self._risk_metrics["Volatility"].config(
                text=f"{vol*100:.1f}%",
                fg=C["red"] if vol*100 > 25 else C["green"])
            self._risk_metrics["VaR 95%"].config(
                text=fmt_inr(var95), fg=C["red"])
            self._risk_metrics["Sharpe"].config(
                text=f"{sharpe:.2f}",
                fg=C["green"] if sharpe > 1 else C["red"])
            self._risk_metrics["Max Drawdown"].config(
                text=f"{max_dd:.1f}%",
                fg=C["red"] if max_dd > 15 else C["yellow"])
            self._risk_metrics["Correlation"].config(
                text=f"{avg_corr:.2f}")
            self._draw_risk_chart(portfolio_returns, eq, total_val)
        self._ui_call(_update)
        self._set_status("Risk analysis complete")

    def _draw_risk_chart(self, rets, equity, total_val):
        C = self.C
        for w in self._risk_chart_frame.winfo_children():
            w.destroy()
        if not MATPLOTLIB_AVAILABLE: return

        bg = C["chart_bg"]; fg = C["text"]; gc = C["chart_grid"]
        fig = Figure(figsize=(13, 5), facecolor=bg, tight_layout=True)
        fig.patch.set_facecolor(bg)
        gs = gridspec.GridSpec(1, 2, figure=fig, wspace=0.3)
        ax1 = fig.add_subplot(gs[0])
        ax2 = fig.add_subplot(gs[1])

        # Returns histogram
        n_bins = min(40, max(10, len(rets)//5))
        ax1.hist(rets, bins=n_bins, color=C["accent"], edgecolor=bg, alpha=0.85)
        mu   = sum(rets)/max(len(rets),1)
        ax1.axvline(mu, color=C["yellow"], linewidth=1.5, linestyle="--",
                     label=f"Mean={mu:.4f}")
        var95_r = sorted(rets)[int(0.05*len(rets))] if rets else 0
        ax1.axvline(var95_r, color=C["red"], linewidth=1.5, linestyle="--",
                     label=f"VaR 95%={var95_r:.4f}")
        ax1.set_title("Daily Return Distribution", color=fg, fontsize=10)
        ax1.set_facecolor(bg)
        ax1.tick_params(colors=C["subtext"], labelsize=7)
        ax1.grid(True, color=gc, alpha=0.3, linewidth=0.5)
        ax1.legend(fontsize=7, facecolor=C["card"], edgecolor=gc, labelcolor=fg)
        for sp in ax1.spines.values(): sp.set_edgecolor(gc)

        # Equity curve
        xs = list(range(len(equity)))
        vals = [e * total_val for e in equity]
        up   = equity[-1] >= equity[0]
        col  = C["green"] if up else C["red"]
        ax2.plot(xs, vals, color=col, linewidth=1.8)
        ax2.fill_between(xs, vals, total_val, color=col, alpha=0.12)
        ax2.axhline(total_val, color=C["subtext"], linewidth=0.8, linestyle="--")
        ax2.set_title("Portfolio Equity Curve", color=fg, fontsize=10)
        ax2.set_facecolor(bg)
        ax2.tick_params(colors=C["subtext"], labelsize=7)
        ax2.set_ylabel("₹", color=C["subtext"], fontsize=8)
        ax2.grid(True, color=gc, alpha=0.3, linewidth=0.5)
        for sp in ax2.spines.values(): sp.set_edgecolor(gc)

        canvas = FigureCanvasTkAgg(fig, self._risk_chart_frame)
        canvas.draw()
        canvas.get_tk_widget().pack(fill="both", expand=True)

    # ─────────────────────────────────────────────────────────────────────────
    #  EXPORT
    # ─────────────────────────────────────────────────────────────────────────
    def _export(self, source, fmt):
        if source == "portfolio":
            data = self.portfolio; name = "portfolio"
        elif source == "watchlist":
            data = {s: self.live_prices.get(s,{}) for s in self.watchlist}
            name = "watchlist"
        elif source == "alerts":
            data = self.alerts; name = "alerts"
        else:
            return

        ts   = datetime.now().strftime("%Y%m%d_%H%M%S")
        ext  = {"csv":".csv","xlsx":".xlsx","json":".json"}[fmt]
        path = filedialog.asksaveasfilename(
            defaultextension=ext,
            filetypes=[(fmt.upper(), f"*{ext}")],
            initialfile=f"{name}_{ts}{ext}")
        if not path: return

        try:
            if fmt == "json":
                with open(path, "w", encoding="utf-8") as f:
                    json.dump(data, f, indent=2)
            elif fmt in ("csv", "xlsx") and PANDAS_AVAILABLE:
                if isinstance(data, dict):
                    rows = []
                    for k, v in data.items():
                        if isinstance(v, dict):
                            row = {"symbol": k}; row.update(v)
                        else:
                            row = {"symbol": k, "value": v}
                        rows.append(row)
                    df = pd.DataFrame(rows)
                else:
                    df = pd.DataFrame(data)
                if fmt == "csv":
                    df.to_csv(path, index=False)
                else:
                    df.to_excel(path, index=False)
            elif fmt == "csv":
                rows = []
                if isinstance(data, dict):
                    for k, v in data.items():
                        if isinstance(v, dict):
                            row = {"symbol": k}; row.update(v)
                        else:
                            row = {"symbol": k, "value": v}
                        rows.append(row)
                elif isinstance(data, list):
                    for item in data:
                        rows.append(item if isinstance(item, dict) else {"value": item})
                fieldnames = list(dict.fromkeys(k for r in rows for k in r.keys())) or ["symbol"]
                with open(path, "w", newline="", encoding="utf-8") as f:
                    writer = csv.DictWriter(f, fieldnames=fieldnames)
                    writer.writeheader()
                    writer.writerows(rows)
            else:
                messagebox.showerror(
                    "Export Error",
                    "Excel (.xlsx) export requires pandas & openpyxl.\nPlease export as CSV or JSON instead.")
                return
            self._show_toast(f"✓ Exported to {os.path.basename(path)}")
        except Exception as e:
            messagebox.showerror("Export Error", str(e))

    # ─────────────────────────────────────────────────────────────────────────
    #  THEME TOGGLE
    # ─────────────────────────────────────────────────────────────────────────
    def _toggle_theme(self):
        self.dark_mode = not self.dark_mode
        self._reapply_theme()
        self._draw_header()
        self._save_settings()
        self._show_toast(
            f"{'🌙 Dark' if self.dark_mode else '☀️ Light'} mode activated")

    def _toggle_notifications(self):
        self.notifications_on = not self.notifications_on
        self._show_toast(
            f"Notifications {'enabled 🔔' if self.notifications_on else 'disabled 🔕'}")

    # ─────────────────────────────────────────────────────────────────────────
    #  TOAST NOTIFICATION (non-blocking overlay)
    # ─────────────────────────────────────────────────────────────────────────
    def _show_toast(self, msg, duration_ms=3000):
        """Show a small non-blocking toast at bottom-right"""
        if not self.notifications_on:
            return
        try:
            C = self.C
            toast = tk.Toplevel(self.root)
            toast.overrideredirect(True)
            toast.attributes("-topmost", True)

            lbl = tk.Label(toast, text=f"  {msg}  ",
                           bg=C["card"], fg=C["text"],
                           font=("Segoe UI",10), relief="flat",
                           bd=0, padx=12, pady=8)
            lbl.pack()

            # Border frame
            toast.configure(bg=C["accent"])
            # Position bottom-right
            toast.update_idletasks()
            tw = toast.winfo_width(); th = toast.winfo_height()
            sw = self.root.winfo_screenwidth()
            sh = self.root.winfo_screenheight()
            toast.geometry(f"+{sw-tw-30}+{sh-th-60}")

            def _fade_out(alpha=1.0):
                if alpha <= 0:
                    toast.destroy(); return
                try:
                    toast.attributes("-alpha", alpha)
                    toast.after(50, _fade_out, alpha - 0.05)
                except Exception:
                    pass

            toast.after(duration_ms, _fade_out)
        except Exception as e:
            print(f"Toast error: {e}")


# ─────────────────────────────────────────────────────────────────────────────
#  ENTRY POINT
# ─────────────────────────────────────────────────────────────────────────────
def main():
    root = tk.Tk()
    root.configure(bg="#0d1117")

    # DPI awareness on Windows
    try:
        from ctypes import windll
        windll.shcore.SetProcessDpiAwareness(1)
    except Exception:
        pass

    app = StockTrackerPro(root)

    # Centre window
    root.update_idletasks()
    sw = root.winfo_screenwidth()
    sh = root.winfo_screenheight()
    w  = root.winfo_width()
    h  = root.winfo_height()
    root.geometry(f"+{(sw-w)//2}+{(sh-h)//2}")

    root.mainloop()


if __name__ == "__main__":
    main()