"""Financial goal planning and compounding calculations."""

from __future__ import annotations

from dataclasses import dataclass

from scipy.optimize import brentq


@dataclass(frozen=True)
class GoalPlanResult:
    """Structured output for a financial goal calculation."""

    goal_name: str
    current_savings: float
    monthly_contribution: float
    duration_years: int
    total_months: int
    total_contributions: float
    target_input: float
    target_in_todays_money: bool
    inflation_pct: float
    future_target: float
    expected_annual_return_pct: float
    projected_value: float
    required_investment_growth: float
    required_annual_return_pct: float | None
    shortfall_or_surplus: float
    is_funded: bool
    additional_monthly_savings_needed: float
    status_note: str


def annual_to_monthly_rate(annual_rate: float) -> float:
    """Convert an effective annual rate (decimal) to an effective monthly rate."""
    if annual_rate <= -1.0:
        return -0.999999
    return (1.0 + annual_rate) ** (1.0 / 12.0) - 1.0


def future_value_monthly(
    initial_amount: float,
    monthly_contribution: float,
    annual_rate: float,
    years: float,
) -> float:
    """Compute future value with monthly compounding and end-of-month contributions."""
    months = int(round(years * 12))
    if months <= 0:
        return float(initial_amount)

    r_m = annual_to_monthly_rate(annual_rate)
    if abs(r_m) < 1e-12:
        return float(initial_amount + monthly_contribution * months)

    growth_factor = (1.0 + r_m) ** months
    fv_initial = initial_amount * growth_factor
    fv_contrib = monthly_contribution * ((growth_factor - 1.0) / r_m)
    return float(fv_initial + fv_contrib)


def calculate_required_annual_return(
    initial_amount: float,
    monthly_contribution: float,
    target_amount: float,
    years: float,
) -> float | None:
    """Solve for the annual return required to reach target_amount."""
    months = int(round(years * 12))
    if months <= 0 or target_amount <= 0:
        return None
    total_principal = initial_amount + monthly_contribution * months
    if total_principal <= 0:
        return None
    if abs(total_principal - target_amount) < 1e-6:
        return 0.0

    def obj(r_ann: float) -> float:
        return future_value_monthly(initial_amount, monthly_contribution, r_ann, years) - target_amount

    if obj(0.0) >= 0:
        # Goal is achievable with 0% or even negative return; find exact negative rate if > 0
        try:
            return float(brentq(obj, -0.95, 0.0, xtol=1e-7))
        except ValueError:
            return 0.0

    try:
        return float(brentq(obj, 0.0, 5.0, xtol=1e-7))
    except ValueError:
        return None


def additional_monthly_savings_needed(
    initial_amount: float,
    current_monthly_contribution: float,
    target_amount: float,
    annual_rate: float,
    years: float,
) -> float:
    """Compute extra monthly contribution needed to close a projected shortfall."""
    months = int(round(years * 12))
    if months <= 0:
        return 0.0

    projected = future_value_monthly(
        initial_amount, current_monthly_contribution, annual_rate, years
    )
    if projected >= target_amount:
        return 0.0

    r_m = annual_to_monthly_rate(annual_rate)
    if abs(r_m) < 1e-12:
        needed_total_monthly = (target_amount - initial_amount) / months
    else:
        growth_factor = (1.0 + r_m) ** months
        annuity_factor = (growth_factor - 1.0) / r_m
        needed_total_monthly = (target_amount - initial_amount * growth_factor) / annuity_factor

    return float(max(0.0, needed_total_monthly - current_monthly_contribution))


def evaluate_goal(
    goal_name: str,
    current_savings: float,
    target_amount: float,
    monthly_contribution: float,
    duration_years: int,
    inflation_pct: float,
    expected_annual_return_pct: float,
    target_in_todays_money: bool = True,
) -> GoalPlanResult:
    """Validate inputs and compute complete financial goal metrics."""
    if current_savings < 0:
        raise ValueError("Current savings cannot be negative.")
    if target_amount <= 0:
        raise ValueError("Target amount must be greater than zero.")
    if monthly_contribution < 0:
        raise ValueError("Monthly contribution cannot be negative.")
    if duration_years <= 0:
        raise ValueError("Duration in years must be at least 1.")
    if inflation_pct <= -100.0:
        raise ValueError("Inflation assumption must be greater than -100%.")
    if expected_annual_return_pct <= -100.0:
        raise ValueError("Expected annual return must be greater than -100%.")

    inf_dec = inflation_pct / 100.0
    ret_dec = expected_annual_return_pct / 100.0
    total_months = duration_years * 12
    total_contributions = float(current_savings + monthly_contribution * total_months)

    future_target = (
        float(target_amount * ((1.0 + inf_dec) ** duration_years))
        if target_in_todays_money
        else float(target_amount)
    )

    projected = future_value_monthly(
        current_savings, monthly_contribution, ret_dec, duration_years
    )
    req_growth = float(future_target - total_contributions)
    req_return = calculate_required_annual_return(
        current_savings, monthly_contribution, future_target, duration_years
    )
    req_return_pct = req_return * 100.0 if req_return is not None else None
    diff = float(projected - future_target)
    extra_monthly = additional_monthly_savings_needed(
        current_savings, monthly_contribution, future_target, ret_dec, duration_years
    )

    if current_savings >= future_target:
        note = "Already funded by current savings alone (even at 0% return)."
    elif total_contributions >= future_target:
        note = "Contributions alone cover the future target; positive returns provide extra buffer."
    elif diff >= 0:
        note = "Projected to meet or exceed the future target under the selected assumptions."
    else:
        note = "Projected shortfall under the selected return assumption; consider higher savings or horizon."

    return GoalPlanResult(
        goal_name=goal_name.strip() or "Financial Goal",
        current_savings=float(current_savings),
        monthly_contribution=float(monthly_contribution),
        duration_years=int(duration_years),
        total_months=total_months,
        total_contributions=total_contributions,
        target_input=float(target_amount),
        target_in_todays_money=target_in_todays_money,
        inflation_pct=float(inflation_pct),
        future_target=future_target,
        expected_annual_return_pct=float(expected_annual_return_pct),
        projected_value=projected,
        required_investment_growth=req_growth,
        required_annual_return_pct=req_return_pct,
        shortfall_or_surplus=diff,
        is_funded=diff >= 0,
        additional_monthly_savings_needed=extra_monthly,
        status_note=note,
    )
