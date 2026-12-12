"""Strategy backtesting engine with Indian brokerage/STT/slippage, SL/TP, and Buy & Hold benchmark."""

from __future__ import annotations

from typing import Any

import numpy as np

from stock_tracker.analytics.indicators import calc_bollinger, calc_macd, calc_rsi, calc_sma, calc_supertrend


def run_backtest(
    ohlcv: dict[str, Any],
    strategy: str = "MA Crossover",
    capital: float = 100_000.0,
    fast: int = 10,
    slow: int = 30,
    stop_loss_pct: float = 0.0,
    take_profit_pct: float = 0.0,
    slippage_pct: float = 0.05,
    brokerage_pct: float = 0.10,
) -> dict[str, Any]:
    """Run a realistic long-only backtest with transaction costs and benchmark comparison."""
    closes = [float(x) for x in ohlcv.get("Close", [])]
    highs = [float(x) for x in ohlcv.get("High", closes)]
    lows = [float(x) for x in ohlcv.get("Low", closes)]
    dates = list(ohlcv.get("index", [str(i) for i in range(len(closes))]))
    n = len(closes)

    if n < 10:
        raise ValueError("Not enough historical bars for backtesting")
    if capital <= 0:
        raise ValueError("Initial capital must be positive")
    if strategy == "MA Crossover" and (fast <= 0 or slow <= 0 or fast >= slow):
        raise ValueError("Require 0 < Fast MA < Slow MA")

    signals = [0] * n
    if strategy == "MA Crossover":
        sma_f = calc_sma(closes, fast)
        sma_s = calc_sma(closes, slow)
        for i in range(1, n):
            if sma_f[i] is not None and sma_s[i] is not None and sma_f[i - 1] is not None and sma_s[i - 1] is not None:
                if sma_f[i] > sma_s[i] and sma_f[i - 1] <= sma_s[i - 1]:
                    signals[i] = 1
                elif sma_f[i] < sma_s[i] and sma_f[i - 1] >= sma_s[i - 1]:
                    signals[i] = -1
    elif strategy == "RSI Reversal":
        rsi = calc_rsi(closes)
        for i in range(1, n):
            if rsi[i] < 30 and rsi[i - 1] >= 30:
                signals[i] = 1
            elif rsi[i] > 70 and rsi[i - 1] <= 70:
                signals[i] = -1
    elif strategy == "MACD Signal":
        macd_l, sig_l, _ = calc_macd(closes)
        for i in range(1, n):
            if macd_l[i] > sig_l[i] and macd_l[i - 1] <= sig_l[i - 1]:
                signals[i] = 1
            elif macd_l[i] < sig_l[i] and macd_l[i - 1] >= sig_l[i - 1]:
                signals[i] = -1
    elif strategy == "Bollinger Breakout":
        _mid, up, lo = calc_bollinger(closes)
        for i in range(1, n):
            if closes[i] > up[i] and closes[i - 1] <= up[i - 1]:
                signals[i] = 1
            elif closes[i] < lo[i] and closes[i - 1] >= lo[i - 1]:
                signals[i] = -1
    elif strategy == "Supertrend":
        _st, direction = calc_supertrend(highs, lows, closes)
        for i in range(1, n):
            if direction[i] == 1 and direction[i - 1] == -1:
                signals[i] = 1
            elif direction[i] == -1 and direction[i - 1] == 1:
                signals[i] = -1
    else:
        raise ValueError(f"Unknown strategy: {strategy}")

    cost_rate = (slippage_pct + brokerage_pct) / 100.0
    cash = capital
    position = 0.0
    entry_price = 0.0
    equity: list[float] = []
    trades: list[dict[str, Any]] = []

    for i in range(n):
        px = closes[i]
        exit_reason = ""
        if position > 0:
            if stop_loss_pct > 0 and px <= entry_price * (1.0 - stop_loss_pct / 100.0):
                exit_reason = "Stop-Loss"
            elif take_profit_pct > 0 and px >= entry_price * (1.0 + take_profit_pct / 100.0):
                exit_reason = "Take-Profit"
            elif signals[i] == -1:
                exit_reason = "Signal"

        if signals[i] == 1 and position == 0 and cash > 0:
            exec_px = px * (1.0 + cost_rate)
            position = cash / exec_px
            entry_price = exec_px
            cash = 0.0
            trades.append({"type": "BUY", "date": dates[i], "price": round(exec_px, 2), "pnl": 0.0, "reason": "Signal"})
        elif exit_reason and position > 0:
            exec_px = px * (1.0 - cost_rate)
            proceeds = position * exec_px
            pnl = proceeds - (position * entry_price)
            cash = proceeds
            position = 0.0
            trades.append({"type": "SELL", "date": dates[i], "price": round(exec_px, 2), "pnl": round(pnl, 2), "reason": exit_reason})

        equity.append(round(cash + position * px, 2))

    # Buy & Hold benchmark
    bh_shares = capital / (closes[0] * (1.0 + cost_rate))
    bh_equity = [round(bh_shares * px, 2) for px in closes]

    final_eq = equity[-1]
    total_ret = (final_eq - capital) / capital * 100.0
    bh_ret = (bh_equity[-1] - capital) / capital * 100.0
    years = max(n / 252.0, 1.0 / 12.0)
    cagr = ((final_eq / capital) ** (1.0 / years) - 1.0) * 100.0

    rets = np.diff(np.array(equity, dtype=float)) / np.array(equity[:-1], dtype=float)
    mu = float(np.mean(rets)) if len(rets) else 0.0
    sd = float(np.std(rets, ddof=1)) if len(rets) > 1 else 0.0
    sharpe = (mu / sd * np.sqrt(252.0)) if sd > 1e-12 else 0.0

    eq_arr = np.array(equity, dtype=float)
    peaks = np.maximum.accumulate(eq_arr)
    dd_arr = (peaks - eq_arr) / peaks * 100.0
    max_dd = float(np.max(dd_arr)) if len(dd_arr) else 0.0

    sell_trades = [t for t in trades if t["type"] == "SELL"]
    wins = [t["pnl"] for t in sell_trades if t["pnl"] > 0]
    losses = [abs(t["pnl"]) for t in sell_trades if t["pnl"] < 0]
    win_rate = (len(wins) / len(sell_trades) * 100.0) if sell_trades else 0.0
    profit_factor = (sum(wins) / sum(losses)) if losses else (float("inf") if wins else 0.0)

    return {
        "metrics": {
            "total_return_pct": round(total_ret, 2),
            "benchmark_return_pct": round(bh_ret, 2),
            "cagr_pct": round(cagr, 2),
            "sharpe": round(sharpe, 2),
            "max_drawdown_pct": round(max_dd, 2),
            "win_rate_pct": round(win_rate, 1),
            "profit_factor": round(profit_factor, 2) if profit_factor != float("inf") else 99.99,
            "trades_count": len(sell_trades),
            "final_equity": round(final_eq, 2),
        },
        "dates": dates,
        "closes": closes,
        "equity": equity,
        "benchmark_equity": bh_equity,
        "drawdown_pct": [round(-float(x), 2) for x in dd_arr],
        "trades": trades,
    }
