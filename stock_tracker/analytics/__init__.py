"""Analytics package: indicators, portfolio math, risk, backtesting, and screener."""

from .backtester import run_backtest
from .indicators import (
    calc_atr,
    calc_bollinger,
    calc_ema,
    calc_macd,
    calc_rsi,
    calc_sma,
    calc_supertrend,
    calc_vwap,
    detect_support_resistance,
)
from .portfolio_math import compute_portfolio_curve, compute_xirr, summarize_portfolio
from .risk import analyze_portfolio_risk
from .screener import run_screener

__all__ = [
    "analyze_portfolio_risk",
    "calc_atr",
    "calc_bollinger",
    "calc_ema",
    "calc_macd",
    "calc_rsi",
    "calc_sma",
    "calc_supertrend",
    "calc_vwap",
    "compute_portfolio_curve",
    "compute_xirr",
    "detect_support_resistance",
    "run_backtest",
    "run_screener",
    "summarize_portfolio",
]
