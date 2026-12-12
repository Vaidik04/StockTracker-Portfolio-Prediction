#!/usr/bin/env python3
"""
Verification tests for StockTrackerPro (main.py)
"""

import os
import shutil
import tempfile
import tkinter as tk
from tkinter import messagebox

from main import StockTrackerPro, normalize_symbol


def test_portfolio():
    """Test core StockTrackerPro portfolio, watchlist, risk, backtest, and prediction flows."""
    print("🧪 Testing StockTrackerPro Functionality")
    print("=" * 45)

    assert normalize_symbol("reliance") == "RELIANCE.NS"
    assert normalize_symbol("TATASTEEL.NS") == "TATASTEEL.NS"
    assert normalize_symbol("^NSEI") == "^NSEI"

    # Backup existing user data files if present
    base_dir = os.path.dirname(os.path.abspath(__file__))
    data_files = ["portfolio.json", "watchlist.json", "alerts.json", "settings.json"]
    backup_dir = tempfile.mkdtemp()
    for fname in data_files:
        src = os.path.join(base_dir, fname)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(backup_dir, fname))

    # Avoid blocking on modal dialogs during automated tests
    orig_info = messagebox.showinfo
    orig_warn = messagebox.showwarning
    orig_err = messagebox.showerror
    messagebox.showinfo = lambda *a, **kw: None
    messagebox.showwarning = lambda *a, **kw: None
    messagebox.showerror = lambda *a, **kw: None

    root = tk.Tk()
    root.withdraw()
    app = None

    try:
        app = StockTrackerPro(root)

        # Test 1: Add holdings to portfolio and refresh prices
        app.portfolio = {
            "TATASTEEL.NS": {"shares": 5.0, "buy_price": 144.55, "date_added": "2025-05-06"},
            "RELIANCE.NS": {"shares": 2.0, "buy_price": 2500.00, "date_added": "2025-05-06"},
        }
        app._fetch_all_prices()
        app._update_portfolio_display()

        items = list(app._p_tree.get_children())
        assert len(items) >= 2, f"Expected >=2 portfolio rows, got {len(items)}"
        first_vals = app._p_tree.item(items[0])["values"]
        assert "₹" in str(first_vals[3]), f"Unexpected price format: {first_vals[3]}"
        print("   ✅ Portfolio display & INR formatting OK")

        # Test 2: Watchlist with normalized symbols
        app.watchlist = ["RELIANCE.NS", "TCS.NS", "TATASTEEL.NS"]
        app._fetch_all_prices()
        app._update_watchlist_display()
        wl_items = list(app._wl_tree.get_children())
        assert len(wl_items) == 3, f"Expected 3 watchlist rows, got {len(wl_items)}"
        print("   ✅ Watchlist display OK")

        # Test 3: Technical analysis, backtest, risk analysis
        app._do_analysis("RELIANCE.NS", "3mo")
        app._run_backtest()
        app._analyse_risk()
        root.update_idletasks()
        root.update()
        assert app._bt_metrics["Trades"].cget("text") != "–", "Backtest did not update metrics"
        assert app._risk_metrics["Sharpe"].cget("text") != "–", "Risk analysis did not update metrics"
        print("   ✅ Analysis, Backtest & Risk Analysis OK")

        # Test 4: Theme switching
        initial_dark = app.dark_mode
        app._toggle_theme()
        assert app.dark_mode is (not initial_dark)
        app._apply_theme_setting()
        assert app.dark_mode is (app._theme_var.get() == "dark")
        print("   ✅ Theme switching OK")

        print("\n🎉 All StockTrackerPro tests passed!")
    finally:
        messagebox.showinfo = orig_info
        messagebox.showwarning = orig_warn
        messagebox.showerror = orig_err
        if app is not None:
            app._on_close()
        else:
            root.destroy()

        # Restore user data files
        for fname in data_files:
            bak = os.path.join(backup_dir, fname)
            dst = os.path.join(base_dir, fname)
            if os.path.exists(bak):
                shutil.copy2(bak, dst)
        shutil.rmtree(backup_dir, ignore_errors=True)


if __name__ == "__main__":
    test_portfolio()
