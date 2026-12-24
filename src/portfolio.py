"""Portfolio allocation validation and historical hypothetical simulation."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.goal_calculator import annual_to_monthly_rate
from src.metrics import (
    annualized_volatility,
    cagr_from_series,
    calculate_xirr,
    calmar_ratio,
    historical_var_cvar,
    max_drawdown,
    sharpe_ratio,
    sortino_ratio,
)


def validate_weights(weights: dict[str, float], tolerance: float = 1e-4) -> dict[str, float]:
    """Validate that portfolio weights are non-negative and sum to 100% (or 1.0)."""
    cleaned = {k: float(v) for k, v in weights.items()}
    if any(v < -tolerance for v in cleaned.values()):
        raise ValueError("Portfolio weights cannot be negative.")
    total = sum(cleaned.values())
    if abs(total - 100.0) <= 0.1:
        return {k: v / 100.0 for k, v in cleaned.items()}
    if abs(total - 1.0) <= tolerance:
        return cleaned
    raise ValueError(f"Portfolio weights must sum to 100% (currently {total:.2f}%).")


def _should_rebalance(month_idx: int, freq: str) -> bool:
    if month_idx == 0:
        return True
    f = freq.lower()
    if f == "monthly":
        return True
    if f == "quarterly":
        return month_idx % 3 == 0
    if f == "annual":
        return month_idx % 12 == 0
    return False


def simulate_historical_portfolio(
    wide_prices: pd.DataFrame,
    weights_pct: dict[str, float],
    initial_investment: float = 100_000.0,
    monthly_contribution: float = 0.0,
    fd_annual_rate_pct: float = 6.5,
    rebalance_freq: str = "Annual",
    annual_fee_pct: float = 0.0,
    tax_on_gains_pct: float = 0.0,
) -> dict[str, Any]:
    """Simulate a portfolio on aligned historical monthly prices with explicit FD, fee, and tax assumptions."""
    norm_weights = validate_weights(weights_pct)
    market_assets = [a for a in ("NIFTY50", "GOLD", "SILVER") if norm_weights.get(a, 0.0) > 0]

    if market_assets:
        missing_cols = [a for a in market_assets if a not in wide_prices.columns]
        if missing_cols:
            raise ValueError(f"Missing price series for selected assets: {missing_cols}")
        aligned_prices = wide_prices[market_assets].dropna(how="any").sort_index()
    else:
        # 100% FD scenario: use available dates index or synthetic monthly dates
        aligned_prices = wide_prices.dropna(how="all").sort_index()

    if len(aligned_prices) < 2:
        raise ValueError("At least 2 overlapping monthly observations are required.")

    market_rets = aligned_prices[market_assets].pct_change().dropna() if market_assets else pd.DataFrame(index=aligned_prices.index[1:])
    dates = market_rets.index
    fd_monthly_rate = annual_to_monthly_rate(fd_annual_rate_pct / 100.0)
    fee_monthly_drag = annual_to_monthly_rate(annual_fee_pct / 100.0) if annual_fee_pct > 0 else 0.0

    all_keys = ["NIFTY50", "GOLD", "SILVER", "FD"]
    holdings = {k: initial_investment * norm_weights.get(k, 0.0) for k in all_keys}
    twr_index = 1.0
    twr_series = [100_000.0]
    val_series = [float(initial_investment)]
    contrib_series = [float(initial_investment)]
    cum_contrib = float(initial_investment)
    cash_flows: list[tuple[pd.Timestamp, float]] = [
        (pd.Timestamp(aligned_prices.index[0]), -float(initial_investment))
    ]

    for idx, dt in enumerate(dates):
        prev_total = sum(holdings.values())
        # Apply returns for each sleeve minus optional monthly fee drag
        for k in all_keys:
            r = fd_monthly_rate if k == "FD" else float(market_rets.loc[dt, k]) if k in market_rets.columns else 0.0
            holdings[k] *= (1.0 + r) * (1.0 - fee_monthly_drag)

        post_return_total = sum(holdings.values())
        period_ret = (post_return_total / prev_total - 1.0) if prev_total > 0 else 0.0
        twr_index *= (1.0 + period_ret)

        # Add monthly contribution at end of month
        if monthly_contribution > 0:
            cum_contrib += monthly_contribution
            cash_flows.append((pd.Timestamp(dt), -float(monthly_contribution)))
            for k in all_keys:
                holdings[k] += monthly_contribution * norm_weights.get(k, 0.0)

        # Rebalance if scheduled
        if _should_rebalance(idx + 1, rebalance_freq):
            total_now = sum(holdings.values())
            for k in all_keys:
                holdings[k] = total_now * norm_weights.get(k, 0.0)

        twr_series.append(twr_index * 100_000.0)
        val_series.append(sum(holdings.values()))
        contrib_series.append(cum_contrib)

    full_dates = [aligned_prices.index[0]] + list(dates)
    history_df = pd.DataFrame(
        {
            "date": pd.to_datetime(full_dates),
            "portfolio_value": val_series,
            "total_contributions": contrib_series,
            "twr_index_100k": twr_series,
        }
    ).set_index("date")
    history_df["investment_gain"] = history_df["portfolio_value"] - history_df["total_contributions"]

    twr_rets = history_df["twr_index_100k"].pct_change().dropna()
    gross_ending_val = float(history_df["portfolio_value"].iloc[-1])
    gross_gains = float(gross_ending_val - cum_contrib)
    tax_paid = max(0.0, gross_gains) * (tax_on_gains_pct / 100.0) if tax_on_gains_pct > 0 else 0.0
    ending_val = gross_ending_val - tax_paid
    total_gains = gross_gains - tax_paid
    cash_flows.append((pd.Timestamp(full_dates[-1]), ending_val))

    var_95, cvar_95 = historical_var_cvar(twr_rets, confidence=0.95)

    return {
        "history": history_df,
        "start_date": history_df.index[0].strftime("%Y-%m-%d"),
        "end_date": history_df.index[-1].strftime("%Y-%m-%d"),
        "months": len(dates),
        "ending_value": ending_val,
        "gross_ending_value": gross_ending_val,
        "tax_paid": tax_paid,
        "total_contributions": cum_contrib,
        "investment_gains": total_gains,
        "twr_cagr": cagr_from_series(history_df["twr_index_100k"], frequency="monthly"),
        "xirr": calculate_xirr(cash_flows),
        "annualized_volatility": annualized_volatility(twr_rets, frequency="monthly"),
        "max_drawdown": max_drawdown(history_df["twr_index_100k"]),
        "sharpe_ratio": sharpe_ratio(twr_rets, risk_free_annual=fd_annual_rate_pct / 100.0, frequency="monthly"),
        "sortino_ratio": sortino_ratio(twr_rets, risk_free_annual=fd_annual_rate_pct / 100.0, frequency="monthly"),
        "calmar_ratio": calmar_ratio(history_df["twr_index_100k"], frequency="monthly"),
        "var_95": var_95,
        "cvar_95": cvar_95,
    }
