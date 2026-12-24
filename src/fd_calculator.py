"""Fixed Deposit (FD) maturity and inflation-adjusted return calculator."""

from __future__ import annotations

from dataclasses import dataclass

import pandas as pd

from src.inflation import purchasing_power_future

COMPOUNDING_FREQ = {
    "Monthly": 12,
    "Quarterly": 4,
    "Half-Yearly": 2,
    "Annual": 1,
}


@dataclass(frozen=True)
class FDResult:
    """Result of a Fixed Deposit calculation."""

    principal: float
    annual_rate_pct: float
    tenure_years: float
    compounding_frequency: str
    maturity_amount: float
    interest_earned: float
    inflation_pct: float
    real_maturity_value: float
    effective_annual_yield_pct: float
    tax_slab_pct: float = 0.0
    tax_on_interest: float = 0.0
    post_tax_maturity: float = 0.0
    post_tax_real_value: float = 0.0


def calculate_fd_maturity(
    principal: float,
    annual_rate_pct: float,
    tenure_years: float,
    compounding_frequency: str = "Quarterly",
    inflation_pct: float = 5.0,
    tax_slab_pct: float = 0.0,
) -> FDResult:
    """Calculate FD maturity, interest earned, post-tax maturity, and inflation-adjusted value."""
    if principal <= 0:
        raise ValueError("Principal must be greater than zero.")
    if annual_rate_pct < 0:
        raise ValueError("Annual interest rate cannot be negative.")
    if tenure_years <= 0:
        raise ValueError("Tenure must be greater than zero.")
    if compounding_frequency not in COMPOUNDING_FREQ:
        raise ValueError(f"Unsupported compounding frequency: {compounding_frequency}")
    if tax_slab_pct < 0 or tax_slab_pct >= 100:
        raise ValueError("Tax slab must be between 0% and <100%.")

    n = COMPOUNDING_FREQ[compounding_frequency]
    r = annual_rate_pct / 100.0
    maturity = float(principal * ((1.0 + r / n) ** (n * tenure_years)))
    interest = float(maturity - principal)
    real_val = purchasing_power_future(maturity, inflation_pct, int(round(tenure_years))) if tenure_years >= 1 else float(maturity / ((1.0 + inflation_pct / 100.0) ** tenure_years))
    eff_yield = float((((1.0 + r / n) ** n) - 1.0) * 100.0)

    tax_amt = float(interest * (tax_slab_pct / 100.0))
    post_tax_mat = float(maturity - tax_amt)
    post_tax_real = purchasing_power_future(post_tax_mat, inflation_pct, int(round(tenure_years))) if tenure_years >= 1 else float(post_tax_mat / ((1.0 + inflation_pct / 100.0) ** tenure_years))

    return FDResult(
        principal=float(principal),
        annual_rate_pct=float(annual_rate_pct),
        tenure_years=float(tenure_years),
        compounding_frequency=compounding_frequency,
        maturity_amount=maturity,
        interest_earned=interest,
        inflation_pct=float(inflation_pct),
        real_maturity_value=real_val,
        effective_annual_yield_pct=eff_yield,
        tax_slab_pct=float(tax_slab_pct),
        tax_on_interest=tax_amt,
        post_tax_maturity=post_tax_mat,
        post_tax_real_value=post_tax_real,
    )


def compare_fd_tenures(
    principal: float,
    fd_rates_df: pd.DataFrame,
    customer_category: str = "General Public",
    compounding_frequency: str = "Quarterly",
    inflation_pct: float = 5.0,
) -> pd.DataFrame:
    """Compare maturity across bank FD rate slabs using midpoint tenure."""
    if fd_rates_df.empty:
        return pd.DataFrame()

    sub = fd_rates_df[fd_rates_df["customer_category"] == customer_category].copy()
    if sub.empty:
        return pd.DataFrame()

    rows = []
    for _, row in sub.iterrows():
        min_d = row.get("min_days")
        max_d = row.get("max_days")
        if pd.isna(min_d) or pd.isna(max_d):
            continue
        mid_years = ((float(min_d) + float(max_d)) / 2.0) / 365.0
        res = calculate_fd_maturity(
            principal=principal,
            annual_rate_pct=float(row["annual_rate_pct"]),
            tenure_years=mid_years,
            compounding_frequency=compounding_frequency,
            inflation_pct=inflation_pct,
        )
        rows.append(
            {
                "Scheme": row["scheme_name"],
                "Tenure": row["tenure_label"],
                "Effective Date": row["effective_date"],
                "Rate (% p.a.)": float(row["annual_rate_pct"]),
                "Approx. Years": round(mid_years, 2),
                "Maturity (₹)": round(res.maturity_amount, 2),
                "Interest (₹)": round(res.interest_earned, 2),
                "Inflation-Adj. Value (₹)": round(res.real_maturity_value, 2),
            }
        )
    return pd.DataFrame(rows)
