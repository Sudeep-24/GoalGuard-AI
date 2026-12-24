"""Comprehensive deterministic Pytest suite for GoalGuard AI."""

from __future__ import annotations

import numpy as np
import pandas as pd
import pytest

from src.assistant import answer_research_question, parse_intent
from src.backtesting import run_backtest
from src.data_validation import (
    clean_numeric_series,
    parse_dates_column,
    validate_uploaded_price_df,
)
from src.database import DatabaseManager
from src.fd_calculator import calculate_fd_maturity
from src.goal_calculator import (
    calculate_required_annual_return,
    evaluate_goal,
    future_value_monthly,
)
from src.inflation import (
    future_inflation_adjusted_cost,
    purchasing_power_future,
    real_return_fisher,
)
from src.metrics import (
    annualized_volatility,
    calculate_cagr,
    cumulative_return,
    log_returns,
    max_drawdown,
    simple_returns,
)
from src.portfolio import validate_weights
from src.simulation import run_monte_carlo_simulation


@pytest.fixture
def sample_wide_prices() -> pd.DataFrame:
    dates = pd.date_range("2023-01-31", periods=24, freq="ME")
    rng = np.random.default_rng(123)
    nifty = 18000.0 * np.cumprod(1.0 + rng.normal(0.01, 0.03, size=24))
    gold = 55000.0 * np.cumprod(1.0 + rng.normal(0.008, 0.02, size=24))
    silver = 68000.0 * np.cumprod(1.0 + rng.normal(0.009, 0.04, size=24))
    return pd.DataFrame({"NIFTY50": nifty, "GOLD": gold, "SILVER": silver}, index=dates)


def test_csv_excel_validation_cleaning(tmp_path):
    raw = pd.DataFrame(
        {
            "Date": ["2025-01-31", "2025-01-31", "bad-date", "2025-02-28", "2025-03-31"],
            "Price": ["₹1,000.50", "1050.00", "2000", "invalid", "-50"],
        }
    )
    cleaned, rep = validate_uploaded_price_df(raw, "Date", "Price", "INR per 10 grams")
    assert len(cleaned) == 1
    assert cleaned["price"].iloc[0] == pytest.approx(1050.0)
    assert rep["duplicate_count"] == 1
    assert rep["invalid_dates"] == 1
    assert rep["invalid_prices"] == 2  # "invalid" + "-50"

    # Excel round-trip check
    xlsx_path = tmp_path / "test.xlsx"
    raw.to_excel(xlsx_path, index=False)
    loaded = pd.read_excel(xlsx_path)
    cleaned_xl, _ = validate_uploaded_price_df(loaded, "Date", "Price", "INR per 10 grams")
    assert len(cleaned_xl) == 1


def test_date_and_numeric_parsing():
    dates, inv_d = parse_dates_column(pd.Series(["22 Dec 2026", "2025-01-31", "not_a_date", None]))
    assert inv_d == 1
    assert dates.iloc[0] == pd.Timestamp("2026-12-22")

    nums, inv_n = clean_numeric_series(pd.Series(["52,022.53", "₹6,500", "N/A", "bad"]))
    assert inv_n == 2
    assert nums.iloc[0] == pytest.approx(52022.53)
    assert nums.iloc[1] == pytest.approx(6500.0)


def test_return_cagr_vol_drawdown():
    s = pd.Series([100.0, 120.0, 90.0, 121.0])
    sr = simple_returns(s)
    lr = log_returns(s)
    assert len(sr) == 3
    assert len(lr) == 3
    assert cumulative_return(s) == pytest.approx(0.21)
    assert calculate_cagr(100.0, 121.0, 2.0) == pytest.approx(0.10)
    assert calculate_cagr(0.0, 100.0, 2.0) is None
    assert max_drawdown(s) == pytest.approx(-0.25)  # 120 -> 90
    vol = annualized_volatility(sr, frequency="monthly")
    assert vol is not None and vol > 0


def test_inflation_and_fd_calculations():
    assert future_inflation_adjusted_cost(2_000_000.0, 5.0, 7) == pytest.approx(2_814_200.85, rel=1e-4)
    assert purchasing_power_future(100_000.0, 5.0, 2) == pytest.approx(90_702.95, rel=1e-4)
    assert real_return_fisher(10.0, 5.0) == pytest.approx(4.7619, rel=1e-3)

    fd = calculate_fd_maturity(100_000.0, 8.0, 2.0, compounding_frequency="Quarterly", inflation_pct=5.0)
    assert fd.maturity_amount == pytest.approx(117_165.94, rel=1e-4)
    assert fd.interest_earned == pytest.approx(17_165.94, rel=1e-4)
    assert fd.real_maturity_value < fd.maturity_amount


def test_goal_planner_and_edge_cases():
    # Zero return
    fv_zero = future_value_monthly(100_000.0, 10_000.0, 0.0, 2)
    assert fv_zero == pytest.approx(340_000.0)

    # Zero monthly contribution
    res_no_sip = evaluate_goal("Test", 500_000.0, 1_000_000.0, 0.0, 5, 0.0, 10.0, False)
    assert res_no_sip.total_contributions == pytest.approx(500_000.0)
    assert res_no_sip.required_annual_return_pct == pytest.approx(14.87, rel=1e-2)

    # Already funded goal
    res_funded = evaluate_goal("Funded", 2_500_000.0, 2_000_000.0, 0.0, 5, 0.0, 6.0, False)
    assert res_funded.is_funded is True
    assert res_funded.additional_monthly_savings_needed == 0.0

    # Negative expected return
    res_neg = evaluate_goal("Neg", 100_000.0, 200_000.0, 1_000.0, 2, 0.0, -10.0, False)
    assert res_neg.projected_value < 124_000.0

    # Invalid inputs
    with pytest.raises(ValueError):
        evaluate_goal("Bad", -100.0, 100_000.0, 1000.0, 5, 5.0, 8.0)


def test_allocation_validation():
    w = validate_weights({"NIFTY50": 60, "GOLD": 20, "SILVER": 0, "FD": 20})
    assert sum(w.values()) == pytest.approx(1.0)
    with pytest.raises(ValueError):
        validate_weights({"NIFTY50": 60, "GOLD": 20, "SILVER": 0, "FD": 10})
    with pytest.raises(ValueError):
        validate_weights({"NIFTY50": -10, "GOLD": 110})


def test_monte_carlo_reproducibility_and_dimensions(sample_wide_prices):
    weights = {"NIFTY50": 50.0, "GOLD": 25.0, "SILVER": 5.0, "FD": 20.0}
    r1 = run_monte_carlo_simulation(
        sample_wide_prices, weights, 500_000.0, 10_000.0, 2_000_000.0, 5, 5.0, 6.5, 500, 42
    )
    r2 = run_monte_carlo_simulation(
        sample_wide_prices, weights, 500_000.0, 10_000.0, 2_000_000.0, 5, 5.0, 6.5, 500, 42
    )
    assert len(r1["final_wealth"]) == 500
    assert len(r1["fan_df"]) == 61  # 5*12 + 1
    assert np.allclose(r1["final_wealth"], r2["final_wealth"])
    assert 0.0 <= r1["goal_attainment_pct"] <= 100.0
    assert r1["p10"] <= r1["median"] <= r1["p90"]


def test_backtesting_no_lookahead_bias(sample_wide_prices):
    pa = {"NIFTY50": 60.0, "GOLD": 20.0, "SILVER": 0.0, "FD": 20.0}
    # Truncate future data after 2023-12-31
    bt_full = run_backtest(sample_wide_prices, "2023-01-31", "2023-12-31", pa)
    bt_sliced = run_backtest(sample_wide_prices.loc[:"2023-12-31"], "2023-01-31", "2023-12-31", pa)
    assert bt_full["portfolio_a"]["ending_value"] == pytest.approx(
        bt_sliced["portfolio_a"]["ending_value"]
    )


def test_assistant_and_empty_db(tmp_path):
    assert parse_intent("How did gold compare with Nifty 50?") == "asset_compare"
    assert parse_intent("Should I buy Nifty 50 right now?") == "advisory_refusal"
    assert parse_intent("What was silver's worst year?") == "extremes"

    db = DatabaseManager(tmp_path / "empty.db")
    resp = answer_research_question("How did gold compare with Nifty 50?", db=db, is_demo=False)
    assert "No historical price data" in resp["answer"]
