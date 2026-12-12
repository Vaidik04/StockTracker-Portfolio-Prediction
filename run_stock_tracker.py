#!/usr/bin/env python3
"""
Indian Stock Tracker Pro v3.0 — Unified Launcher
Starts the FastAPI server and opens the TradingView-powered Web UI in your browser.
Pass --legacy to launch the classic Tkinter desktop UI instead.
"""

from __future__ import annotations

import argparse
import threading
import time
import webbrowser


def main() -> int:
    parser = argparse.ArgumentParser(description="Indian Stock Tracker Pro v3.0")
    parser.add_argument("--host", default="127.0.0.1")
    parser.add_argument("--port", type=int, default=8000)
    parser.add_argument("--offline", action="store_true", help="Run in offline demo mode")
    parser.add_argument("--no-browser", action="store_true", help="Do not open browser automatically")
    parser.add_argument("--legacy", action="store_true", help="Launch legacy Tkinter desktop UI")
    args = parser.parse_args()

    if args.legacy:
        from main import main as run_legacy_app
        run_legacy_app()
        return 0

    import uvicorn

    from stock_tracker.ui.api import create_app

    app = create_app(offline_mode=args.offline)
    url = f"http://{args.host}:{args.port}"
    print(f"🇮🇳 Indian Stock Tracker Pro v3.0 running at {url}")

    if not args.no_browser:
        def _open() -> None:
            time.sleep(1.0)
            webbrowser.open(url)
        threading.Thread(target=_open, daemon=True).start()

    uvicorn.run(app, host=args.host, port=args.port, log_level="info")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
