"""Page 10: Scenario Comparison."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import bar_comparison_chart
from src.portfolio import simulate_historical_portfolio
from src.simulation import run_monte_carlo_simulation
from src.ui_helpers import (
    get_db,
    load_wide_prices,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Scenario Comparison",
    "Compare saved portfolio and goal scenarios side by side or manage stored SQLite scenarios.",
    is_demo,
)

db, _ = get_db()
wide = load_wide_prices(is_demo=is_demo, frequency="monthly")
scen_df = db.get_saved_scenarios()

if scen_df.empty:
    st.info(
        "No saved scenarios found in SQLite. Go to **Portfolio Simulator** or **Monte Carlo Simulation** "
        "to save at least one scenario, or click below to create two example comparison scenarios."
    )
    if st.button("Create Two Example Scenarios (Growth vs. Conservative)", type="primary"):
        for name, wn, wg, ws, wf in [
            ("Scenario A (Growth 60/20/0/20)", 60.0, 20.0, 0.0, 20.0),
            ("Scenario B (Balanced 30/30/10/30)", 30.0, 30.0, 10.0, 30.0),
        ]:
            w = {"NIFTY50": wn, "GOLD": wg, "SILVER": ws, "FD": wf}
            mc = run_monte_carlo_simulation(wide, w, 500_000.0, 10_000.0, 2_000_000.0, 7, 5.0, 6.5, 2000, 42)
            hist = simulate_historical_portfolio(wide, w, 500_000.0, 10_000.0, 6.5, "Annual")
            db.save_scenario(
                {
                    "scenario_name": name,
                    "goal_name": "House Purchase",
                    "initial_savings": 500_000.0,
                    "monthly_contribution": 10_000.0,
                    "duration_years": 7,
                    "goal_amount": 2_000_000.0,
                    "target_in_todays_money": True,
                    "inflation_pct": 5.0,
                    "fd_rate_pct": 6.5,
                    "weight_nifty": wn,
                    "weight_gold": wg,
                    "weight_silver": ws,
                    "weight_fd": wf,
                    "rebalance_freq": "Annual",
                    "n_simulations": 2000,
                    "random_seed": 42,
                    "median_final_value": mc["median"],
                    "p10_final_value": mc["p10"],
                    "p90_final_value": mc["p90"],
                    "goal_attainment_pct": mc["goal_attainment_pct"],
                    "hist_volatility_pct": round((hist["annualized_volatility"] or 0) * 100, 2),
                    "hist_max_drawdown_pct": round((hist["max_drawdown"] or 0) * 100, 2),
                }
            )
        st.rerun()
    st.stop()

scen_df["Total Contributions (₹)"] = scen_df["initial_savings"] + scen_df["monthly_contribution"] * scen_df["duration_years"] * 12

disp_cols = [
    "scenario_name",
    "duration_years",
    "Total Contributions (₹)",
    "goal_amount",
    "weight_nifty",
    "weight_gold",
    "weight_silver",
    "weight_fd",
    "median_final_value",
    "p10_final_value",
    "goal_attainment_pct",
    "hist_volatility_pct",
    "hist_max_drawdown_pct",
]
st.dataframe(scen_df[disp_cols], use_container_width=True, hide_index=True)

selected = st.multiselect(
    "Select Scenarios to Compare Visually",
    options=scen_df["scenario_name"].tolist(),
    default=scen_df["scenario_name"].tolist()[:3],
)
if selected:
    sub = scen_df[scen_df["scenario_name"].isin(selected)].copy()
    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            bar_comparison_chart(
                sub,
                "scenario_name",
                ["median_final_value", "p10_final_value", "Total Contributions (₹)"],
                "Simulated Wealth & Contributions Comparison",
                "Amount (₹)",
            ),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(
            bar_comparison_chart(
                sub,
                "scenario_name",
                ["goal_attainment_pct"],
                "Estimated Goal Attainment Frequency (%)",
                "Probability (%)",
            ),
            use_container_width=True,
        )

    st.markdown(
        "**Why Outcomes Differ:** Scenarios with higher equity/silver allocations typically exhibit wider dispersion "
        "(higher upside and deeper historical drawdowns), whereas higher FD/gold weights dampen short-term volatility "
        "at the potential cost of lower long-term real growth."
    )

# Delete scenario with confirmation
st.subheader("Manage Saved Scenarios")
del_name = st.selectbox("Select Scenario to Delete", options=scen_df["scenario_name"].tolist())
confirm_del = st.checkbox(f"Confirm permanent deletion of '{del_name}'")
if st.button("Delete Selected Scenario", disabled=not confirm_del):
    if db.delete_scenario(del_name):
        st.success(f"Deleted '{del_name}'.")
        st.rerun()

render_footer_disclaimer()
