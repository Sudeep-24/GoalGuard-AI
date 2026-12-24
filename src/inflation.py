"""Inflation analysis, purchasing power, and real-return calculations."""

from __future__ import annotations

import pandas as pd


def future_inflation_adjusted_cost(
    current_cost: float, annual_inflation_pct: float, years: int
) -> float:
    """Calculate future target cost: Current target * (1 + inflation)^years."""
    if current_cost < 0 or years < 0:
        raise ValueError("Cost and years must be non-negative.")
    return float(current_cost * ((1.0 + annual_inflation_pct / 100.0) ** years))


def purchasing_power_future(
    amount: float, annual_inflation_pct: float, years: int
) -> float:
    """Calculate real purchasing power of a fixed nominal amount after N years."""
    if amount < 0 or years < 0:
        raise ValueError("Amount and years must be non-negative.")
    denom = (1.0 + annual_inflation_pct / 100.0) ** years
    if denom <= 0:
        return 0.0
    return float(amount / denom)


def real_return_fisher(nominal_return_pct: float, inflation_pct: float) -> float:
    """Compute real return (%) via Fisher equation: ((1 + r_nom) / (1 + inf)) - 1."""
    r_nom = nominal_return_pct / 100.0
    inf = inflation_pct / 100.0
    if 1.0 + inf <= 0:
        raise ValueError("Inflation rate cannot be <= -100%.")
    return float((((1.0 + r_nom) / (1.0 + inf)) - 1.0) * 100.0)


def compute_historical_real_returns(
    wide_prices: pd.DataFrame, inflation_df: pd.DataFrame
) -> pd.DataFrame:
    """Compute annual nominal vs inflation-adjusted real returns by calendar year."""
    if wide_prices.empty or inflation_df.empty:
        return pd.DataFrame()

    inf_map = inflation_df.set_index("year")["inflation_pct"].to_dict()
    rows = []
    for col in wide_prices.columns:
        s = wide_prices[col].dropna()
        if len(s) < 2:
            continue
        rets = s.pct_change().dropna()
        annual = (1.0 + rets).groupby(rets.index.year).prod() - 1.0
        for yr, nom_dec in annual.items():
            yr_int = int(yr)
            if yr_int in inf_map:
                nom_pct = float(nom_dec * 100.0)
                inf_pct = float(inf_map[yr_int])
                real_pct = real_return_fisher(nom_pct, inf_pct)
                rows.append(
                    {
                        "Year": yr_int,
                        "Asset": col,
                        "Nominal Return (%)": round(nom_pct, 2),
                        "Official Inflation (%)": round(inf_pct, 2),
                        "Real Return (%)": round(real_pct, 2),
                    }
                )
    return pd.DataFrame(rows)
