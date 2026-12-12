# Indian Stock Tracker Pro v3.0

A modular Indian NSE/BSE equity tracking, portfolio accounting, risk analytics, strategy backtesting, and ML forecasting platform built with **FastAPI**, **SQLite (WAL)**, **scikit-learn**, and **TradingView Lightweight Charts**.

## Key Features

- **Live & Cached Market Data**: Batched `yfinance` quote fetching with SQLite OHLCV/fundamentals caching, IST market-hours awareness, and deterministic offline demo fallback.
- **FIFO Portfolio & Tax Accounting**: Full `BUY`, `SELL`, `DIVIDEND`, `SPLIT`, and `BONUS` ledger with FIFO cost basis, XIRR, realized/unrealized P&L, and Indian STCG/LTCG tax estimation.
- **Institutional Risk Engine**: Aligned-date covariance Beta, Alpha, Sharpe, Sortino, Calmar, 95% Historical VaR & CVaR, pairwise correlation matrix, and sector concentration.
- **Interactive Technicals**: TradingView Lightweight Charts with SMA 20/50, Bollinger Bands, Supertrend, VWAP, RSI(14), MACD, and automatic Support/Resistance pivots.
- **Strategy Backtester**: 5 strategies (`MA Crossover`, `RSI Reversal`, `MACD Signal`, `Bollinger Breakout`, `Supertrend`) with slippage, brokerage, stop-loss/take-profit, and Buy & Hold benchmark.
- **Scale-Invariant ML Forecasting**: `TimeSeriesSplit` walk-forward cross-validation and quantile `GradientBoostingRegressor` (`q10`/`q50`/`q90`) prediction cones.
- **CSV/Excel Import & Export**: Import generic, Zerodha Console, Groww, or Upstox CSVs; export holdings, transactions, and watchlists to CSV, JSON, or `.xlsx`.

## Quick Start

```powershell
# 1. Create and activate Python 3.12+ virtual environment
python -m venv .venv
.\.venv\Scripts\activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Launch the FastAPI server and Web UI
python run_stock_tracker.py
```

### CLI Options

- `python run_stock_tracker.py --offline` — Run in offline demo mode without network calls
- `python run_stock_tracker.py --port 8080 --no-browser` — Custom port without auto-opening browser
- `python run_stock_tracker.py --legacy` — Launch the legacy Tkinter desktop UI (`main.py`)

## Testing & Linting

```powershell
pytest -v
ruff check stock_tracker tests run_stock_tracker.py
```
