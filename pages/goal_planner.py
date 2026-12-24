"""Page 3: Financial Goal Planner."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import line_chart, sensitivity_heatmap
from src.goal_calculator import evaluate_goal, future_value_monthly
from src.ui_helpers import (
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Financial Goal Planner",
    "Explore how savings, monthly contributions, time horizon, inflation, and return assumptions interact.",
    is_demo,
)

with st.form("goal_planner_form"):
    c1, c2, c3 = st.columns(3)
    with c1:
        goal_name = st.text_input("Goal Name", value=st.session_state["goal_name"])
        current_savings = st.number_input(
            "Current Savings (₹)", min_value=0.0, value=float(st.session_state["current_savings"]), step=25_000.0
        )
        target_amount = st.number_input(
            "Target Amount (₹)", min_value=1_000.0, value=float(st.session_state["goal_amount"]), step=50_000.0
        )
    with c2:
        monthly_contribution = st.number_input(
            "Monthly Contribution (₹)", min_value=0.0, value=float(st.session_state["monthly_contribution"]), step=1_000.0
        )
        duration_years = st.number_input(
            "Duration (Years)", min_value=1, max_value=50, value=int(st.session_state["duration_years"]), step=1
        )
        target_basis = st.radio(
            "Target Money Basis",
            options=["Today's money (adjust for inflation)", "Future nominal money"],
            index=0 if st.session_state["target_in_todays_money"] else 1,
        )
    with c3:
        inflation_pct = st.number_input(
            "Inflation Assumption (% p.a.)", min_value=0.0, max_value=25.0, value=float(st.session_state["inflation_pct"]), step=0.25
        )
        expected_return_pct = st.number_input(
            "Hypothetical Annual Return (% p.a.)",
            min_value=-50.0,
            max_value=50.0,
            value=float(st.session_state["expected_return_pct"]),
            step=0.5,
            help="Explicitly chosen assumption for scenario planning; not a guaranteed return.",
        )
        risk_tolerance = st.select_slider(
            "Risk Tolerance Profile", options=["Conservative", "Moderate", "Growth"], value="Moderate"
        )
        preferred_assets = st.multiselect(
            "Preferred Asset Sleeves",
            options=["Nifty 50", "Gold", "Silver", "Fixed Deposit"],
            default=["Nifty 50", "Gold", "Fixed Deposit"],
        )
    submitted = st.form_submit_button("Calculate Goal Plan", type="primary")

target_in_todays = target_basis.startswith("Today's")
st.session_state["goal_name"] = goal_name
st.session_state["current_savings"] = current_savings
st.session_state["goal_amount"] = target_amount
st.session_state["monthly_contribution"] = monthly_contribution
st.session_state["duration_years"] = int(duration_years)
st.session_state["inflation_pct"] = inflation_pct
st.session_state["expected_return_pct"] = expected_return_pct
st.session_state["target_in_todays_money"] = target_in_todays

try:
    res = evaluate_goal(
        goal_name=goal_name,
        current_savings=current_savings,
        target_amount=target_amount,
        monthly_contribution=monthly_contribution,
        duration_years=int(duration_years),
        inflation_pct=inflation_pct,
        expected_annual_return_pct=expected_return_pct,
        target_in_todays_money=target_in_todays,
    )
except ValueError as exc:
    st.error(str(exc))
    st.stop()

m1, m2, m3, m4 = st.columns(4)
m1.metric("Future Target", f"₹{res.future_target:,.0f}")
m2.metric("Total Contributions", f"₹{res.total_contributions:,.0f}")
m3.metric("Projected Value", f"₹{res.projected_value:,.0f}")
m4.metric(
    "Surplus / Shortfall",
    f"₹{res.shortfall_or_surplus:+,.0f}",
    delta="On Track" if res.is_funded else f"Need +₹{res.additional_monthly_savings_needed:,.0f}/mo",
)

m5, m6, m7 = st.columns(3)
m5.metric("Required Investment Growth", f"₹{res.required_investment_growth:,.0f}")
m6.metric(
    "Required Annual Return",
    f"{res.required_annual_return_pct:.2f}% p.a." if res.required_annual_return_pct is not None else "N/A",
)
m7.metric("Extra Monthly Savings Needed", f"₹{res.additional_monthly_savings_needed:,.0f}/mo")

if res.is_funded:
    st.success(f"**{res.goal_name}:** {res.status_note}")
else:
    st.warning(f"**{res.goal_name}:** {res.status_note}")

# Year-by-year trajectory
years_idx = list(range(0, res.duration_years + 1))
proj_vals = [
    future_value_monthly(res.current_savings, res.monthly_contribution, expected_return_pct / 100.0, yr)
    for yr in years_idx
]
contrib_vals = [res.current_savings + res.monthly_contribution * 12 * yr for yr in years_idx]
target_vals = [
    res.target_input * ((1.0 + res.inflation_pct / 100.0) ** yr)
    if res.target_in_todays_money
    else res.future_target
    for yr in years_idx
]

traj_df = pd.DataFrame(
    {
        "Projected Portfolio": proj_vals,
        "Total Contributions": contrib_vals,
        "Goal Target": target_vals,
    },
    index=pd.Index(years_idx, name="Year"),
)
st.plotly_chart(
    line_chart(traj_df, f"{res.goal_name} — Year-by-Year Projection", "Amount (₹)"),
    use_container_width=True,
)

# 2D Goal Sensitivity Matrix (Monthly Contribution x Horizon)
st.subheader("Goal Sensitivity Matrix (Monthly Savings × Time Horizon)")
sip_steps = sorted({max(0.0, monthly_contribution * f) for f in (0.5, 0.75, 1.0, 1.25, 1.5, 2.0)})
yr_steps = sorted({max(1, int(duration_years) + d) for d in (-2, -1, 0, 1, 2, 3)})
matrix_rows = {}
for sip in sip_steps:
    row_label = f"₹{sip:,.0f}/mo"
    matrix_rows[row_label] = {}
    for yr in yr_steps:
        r_eval = evaluate_goal(
            goal_name, current_savings, target_amount, sip, yr, inflation_pct, expected_return_pct, target_in_todays
        )
        matrix_rows[row_label][f"{yr} yrs"] = round(r_eval.shortfall_or_surplus, 0)

sens_df = pd.DataFrame.from_dict(matrix_rows, orient="index")
st.plotly_chart(
    sensitivity_heatmap(
        sens_df,
        title=f"Projected Surplus (+) / Shortfall (-) at {expected_return_pct:.1f}% Return & {inflation_pct:.1f}% Inflation",
    ),
    use_container_width=True,
)

with st.expander("Formulas & Assumptions"):
    st.markdown(
        "- **Effective Monthly Rate:** $r_m = (1 + r_{\\text{annual}})^{1/12} - 1$\n"
        "- **Future Value (End-of-Month Contributions):** $FV = P(1+r_m)^N + C \\cdot \\frac{(1+r_m)^N - 1}{r_m}$\n"
        "- **Inflation Adjustment:** $\\text{Future Target} = \\text{Current Target} \\times (1 + \\text{inflation})^T$\n"
        f"- **Selected Profile:** {risk_tolerance} | **Preferred Sleeves:** {', '.join(preferred_assets) or 'None'}"
    )

render_footer_disclaimer()
