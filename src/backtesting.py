"""Historical portfolio backtesting without look-ahead bias."""

from __future__ import annotations

from typing import Any

import pandas as pd

from src.metrics import annualized_volatility, cagr_from_series, drawdown_series, max_drawdown
from src.portfolio import simulate_historical_portfolio


def run_backtest(
    wide_prices: pd.DataFrame,
    start_date: str,
    end_date: str,
    portfolio_a_weights: dict[str, float],
    portfolio_b_weights: dict[str, float] | None = None,
    benchmark_asset: str = "NIFTY50",
    initial_investment: float = 100_000.0,
    monthly_contribution: float = 5_000.0,
    fd_annual_rate_pct: float = 6.5,
    rebalance_freq: str = "Annual",
    annual_fee_pct: float = 0.0,
    tax_on_gains_pct: float = 0.0,
) -> dict[str, Any]:
    """Backtest up to two portfolios against a benchmark strictly within [start_date, end_date]."""
    mask = (wide_prices.index >= pd.Timestamp(start_date)) & (
        wide_prices.index <= pd.Timestamp(end_date)
    )
    sliced = wide_prices.loc[mask].sort_index()
    if len(sliced) < 2:
        raise ValueError("Selected date range has fewer than 2 observations.")

    res_a = simulate_historical_portfolio(
        sliced,
        weights_pct=portfolio_a_weights,
        initial_investment=initial_investment,
        monthly_contribution=monthly_contribution,
        fd_annual_rate_pct=fd_annual_rate_pct,
        rebalance_freq=rebalance_freq,
        annual_fee_pct=annual_fee_pct,
        tax_on_gains_pct=tax_on_gains_pct,
    )
    res_a["drawdown"] = drawdown_series(res_a["history"]["twr_index_100k"])

    res_b = None
    if portfolio_b_weights is not None:
        res_b = simulate_historical_portfolio(
            sliced,
            weights_pct=portfolio_b_weights,
            initial_investment=initial_investment,
            monthly_contribution=monthly_contribution,
            fd_annual_rate_pct=fd_annual_rate_pct,
            rebalance_freq=rebalance_freq,
            annual_fee_pct=annual_fee_pct,
            tax_on_gains_pct=tax_on_gains_pct,
        )
        res_b["drawdown"] = drawdown_series(res_b["history"]["twr_index_100k"])

    bench_res = None
    if benchmark_asset in sliced.columns:
        bench_weights = {
            "NIFTY50": 100.0 if benchmark_asset == "NIFTY50" else 0.0,
            "GOLD": 100.0 if benchmark_asset == "GOLD" else 0.0,
            "SILVER": 100.0 if benchmark_asset == "SILVER" else 0.0,
            "FD": 0.0,
        }
        # Align benchmark to Portfolio A's exact start/end dates for fair comparison
        common_slice = sliced.loc[res_a["history"].index[0] : res_a["history"].index[-1]]
        if len(common_slice) >= 2:
            bench_res = simulate_historical_portfolio(
                common_slice,
                weights_pct=bench_weights,
                initial_investment=initial_investment,
                monthly_contribution=monthly_contribution,
                fd_annual_rate_pct=fd_annual_rate_pct,
                rebalance_freq="None",
            )
            bench_res["drawdown"] = drawdown_series(bench_res["history"]["twr_index_100k"])

    return {
        "portfolio_a": res_a,
        "portfolio_b": res_b,
        "benchmark": bench_res,
        "benchmark_asset": benchmark_asset,
        "documentation": {
            "dividends": "Nifty 50 data is Price Index only (dividends excluded).",
            "fees_taxes": "Transaction costs, expense ratios, exit loads, and taxes are not deducted.",
            "rebalancing": f"Rebalanced at {rebalance_freq} frequency without look-ahead bias.",
            "price_basis": "Gold and Silver use RBI monthly averages; Nifty 50 uses month-end close.",
            "fd_assumption": f"FD sleeve uses an explicit assumed constant rate of {fd_annual_rate_pct:.2f}% p.a.",
        },
    }
