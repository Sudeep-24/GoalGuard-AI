"""Monte Carlo portfolio simulation using aligned historical block bootstrap."""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from src.goal_calculator import annual_to_monthly_rate
from src.portfolio import validate_weights


def run_monte_carlo_simulation(
    wide_prices: pd.DataFrame,
    weights_pct: dict[str, float],
    initial_investment: float = 500_000.0,
    monthly_contribution: float = 10_000.0,
    goal_amount: float = 2_000_000.0,
    horizon_years: int = 7,
    inflation_pct: float = 5.0,
    fd_rate_pct: float = 6.5,
    n_simulations: int = 5000,
    random_seed: int = 42,
    block_size: int = 3,
    rebalance_freq: str = "Annual",
    target_in_todays_money: bool = True,
) -> dict[str, Any]:
    """Run reproducible Monte Carlo simulations via aligned historical monthly return block bootstrap."""
    if n_simulations < 100 or n_simulations > 50000:
        raise ValueError("Number of simulations must be between 100 and 50,000.")
    if horizon_years < 1 or horizon_years > 50:
        raise ValueError("Horizon must be between 1 and 50 years.")
    if initial_investment < 0 or monthly_contribution < 0 or goal_amount <= 0:
        raise ValueError("Invalid financial inputs for simulation.")

    norm_weights = validate_weights(weights_pct)
    market_assets = [a for a in ("NIFTY50", "GOLD", "SILVER") if norm_weights.get(a, 0.0) > 0]

    if market_assets:
        aligned = wide_prices[market_assets].dropna(how="any").sort_index()
        rets_df = aligned.pct_change().dropna()
        if len(rets_df) < 2:
            raise ValueError("Insufficient aligned historical returns for Monte Carlo simulation.")
    else:
        rets_df = pd.DataFrame(index=pd.RangeIndex(12))

    n_hist_months = len(rets_df)
    n_months = horizon_years * 12
    eff_block = max(1, min(block_size, n_hist_months))
    rng = np.random.default_rng(random_seed)

    fd_m = annual_to_monthly_rate(fd_rate_pct / 100.0)
    inf_m = annual_to_monthly_rate(inflation_pct / 100.0)

    # Sample aligned block start indices to preserve cross-asset correlations
    n_blocks = int(np.ceil(n_months / eff_block))
    if n_hist_months > eff_block:
        max_start = n_hist_months - eff_block
        starts = rng.integers(0, max_start + 1, size=(n_simulations, n_blocks))
    else:
        starts = rng.integers(0, n_hist_months, size=(n_simulations, n_blocks))

    offsets = np.arange(eff_block)[None, None, :]
    sampled_idx = (starts[:, :, None] + offsets) % n_hist_months
    sampled_idx = sampled_idx.reshape(n_simulations, n_blocks * eff_block)[:, :n_months]

    # Build monthly portfolio return matrix (n_simulations, n_months)
    # Using target-weight blended returns per month under periodic rebalancing assumption
    port_rets = np.full((n_simulations, n_months), norm_weights.get("FD", 0.0) * fd_m, dtype=np.float64)
    for asset in market_assets:
        asset_vec = rets_df[asset].to_numpy(dtype=np.float64)
        port_rets += norm_weights[asset] * asset_vec[sampled_idx]

    # Simulate wealth paths (store percentile bands + final values for memory efficiency)
    wealth = np.full(n_simulations, float(initial_investment), dtype=np.float64)
    p10_path = [float(initial_investment)]
    p25_path = [float(initial_investment)]
    p50_path = [float(initial_investment)]
    p75_path = [float(initial_investment)]
    p90_path = [float(initial_investment)]
    contrib_path = [float(initial_investment)]

    for m in range(n_months):
        wealth = wealth * (1.0 + port_rets[:, m]) + monthly_contribution
        wealth = np.maximum(wealth, 0.0)
        q10, q25, q50, q75, q90 = np.percentile(wealth, [10, 25, 50, 75, 90])
        p10_path.append(float(q10))
        p25_path.append(float(q25))
        p50_path.append(float(q50))
        p75_path.append(float(q75))
        p90_path.append(float(q90))
        contrib_path.append(float(initial_investment + monthly_contribution * (m + 1)))

    total_contributions = float(initial_investment + monthly_contribution * n_months)
    effective_goal = (
        float(goal_amount * ((1.0 + inflation_pct / 100.0) ** horizon_years))
        if target_in_todays_money
        else float(goal_amount)
    )
    real_final_wealth = wealth / ((1.0 + inf_m) ** n_months)

    shortfalls = effective_goal - wealth
    unsuccessful = shortfalls[shortfalls > 0]
    median_shortfall = float(np.median(unsuccessful)) if len(unsuccessful) > 0 else 0.0

    goal_attainment_pct = float(np.mean(wealth >= effective_goal) * 100.0)
    prob_below_contrib_pct = float(np.mean(wealth < total_contributions) * 100.0)

    warning = None
    if market_assets and n_hist_months < 24:
        warning = (
            f"Limited aligned historical overlap ({n_hist_months} monthly return observations). "
            "Block bootstrap results are sensitive to this short sample and should be interpreted with caution."
        )

    fan_df = pd.DataFrame(
        {
            "month": np.arange(n_months + 1),
            "year": np.arange(n_months + 1) / 12.0,
            "p10": p10_path,
            "p25": p25_path,
            "p50": p50_path,
            "p75": p75_path,
            "p90": p90_path,
            "contributions": contrib_path,
        }
    )

    return {
        "fan_df": fan_df,
        "final_wealth": wealth,
        "real_final_wealth": real_final_wealth,
        "total_contributions": total_contributions,
        "effective_goal": effective_goal,
        "p10": float(np.percentile(wealth, 10)),
        "p25": float(np.percentile(wealth, 25)),
        "median": float(np.percentile(wealth, 50)),
        "p75": float(np.percentile(wealth, 75)),
        "p90": float(np.percentile(wealth, 90)),
        "real_median": float(np.percentile(real_final_wealth, 50)),
        "goal_attainment_pct": goal_attainment_pct,
        "prob_below_contributions_pct": prob_below_contrib_pct,
        "median_shortfall": median_shortfall,
        "n_hist_months": n_hist_months,
        "warning": warning,
        "method": f"Aligned Historical Monthly Block Bootstrap (block={eff_block}m, rebalance={rebalance_freq}, seed={random_seed})",
    }
