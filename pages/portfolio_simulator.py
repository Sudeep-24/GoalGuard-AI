"""Page 4: Portfolio Simulator."""

from __future__ import annotations

import streamlit as st

from src.charts import allocation_pie_chart, line_chart
from src.portfolio import simulate_historical_portfolio, validate_weights
from src.ui_helpers import (
    get_db,
    load_wide_prices,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Portfolio Simulator",
    "Build hypothetical multi-asset allocations, inspect historical behavior, and save scenarios.",
    is_demo,
)

db, _ = get_db()
wide = load_wide_prices(is_demo=is_demo, frequency="monthly")
if wide.empty:
    st.warning("No monthly price data available.")
    st.stop()

st.subheader("1. Define Portfolio Weights (Must Sum to 100%)")
c1, c2, c3, c4 = st.columns(4)
w_nifty = c1.number_input("Nifty 50 (%)", min_value=0.0, max_value=100.0, value=float(st.session_state["weights"]["NIFTY50"]), step=5.0)
w_gold = c2.number_input("Gold (%)", min_value=0.0, max_value=100.0, value=float(st.session_state["weights"]["GOLD"]), step=5.0)
w_silver = c3.number_input("Silver (%)", min_value=0.0, max_value=100.0, value=float(st.session_state["weights"]["SILVER"]), step=5.0)
w_fd = c4.number_input("Fixed Deposit (%)", min_value=0.0, max_value=100.0, value=float(st.session_state["weights"]["FD"]), step=5.0)

total_w = w_nifty + w_gold + w_silver + w_fd
weights = {"NIFTY50": w_nifty, "GOLD": w_gold, "SILVER": w_silver, "FD": w_fd}

p1, p2, p3, p4 = st.columns(4)
init_inv = p1.number_input("Initial Investment (₹)", min_value=0.0, value=float(st.session_state["current_savings"]), step=25_000.0)
monthly_sip = p2.number_input("Monthly Contribution (₹)", min_value=0.0, value=float(st.session_state["monthly_contribution"]), step=1_000.0)
fd_rate = p3.number_input("Assumed FD Rate (% p.a.)", min_value=0.0, max_value=15.0, value=float(st.session_state["fd_rate_pct"]), step=0.25)
rebalance_freq = p4.selectbox("Rebalancing Frequency", options=["Annual", "Quarterly", "Monthly", "None"], index=0)

if abs(total_w - 100.0) > 0.1:
    st.error(f"Total allocation is {total_w:.1f}%. Adjust weights so they sum to exactly 100%.")
    st.stop()

validate_weights(weights)
st.session_state["weights"] = weights
st.session_state["fd_rate_pct"] = fd_rate
st.session_state["rebalance_freq"] = rebalance_freq

try:
    res = simulate_historical_portfolio(
        wide_prices=wide,
        weights_pct=weights,
        initial_investment=init_inv,
        monthly_contribution=monthly_sip,
        fd_annual_rate_pct=fd_rate,
        rebalance_freq=rebalance_freq,
    )
except ValueError as exc:
    st.error(str(exc))
    st.stop()

st.caption(
    f"Aligned historical evaluation window: **{res['start_date']} to {res['end_date']}** "
    f"({res['months']} monthly return periods). FD sleeve uses explicit assumed rate ({fd_rate:.2f}% p.a.)."
)

k1, k2, k3 = st.columns(3)
k1.metric("Ending Portfolio Value", f"₹{res['ending_value']:,.0f}")
k2.metric("Total Contributions", f"₹{res['total_contributions']:,.0f}")
k3.metric("Investment Gains", f"₹{res['investment_gains']:+,.0f}")

k4, k5, k6, k7 = st.columns(4)
k4.metric("Ann. Volatility", f"{(res['annualized_volatility'] or 0)*100:.2f}%")
k5.metric("Max Drawdown", f"{(res['max_drawdown'] or 0)*100:.2f}%")
k6.metric("Sharpe Ratio", f"{res['sharpe_ratio']:.2f}" if res.get("sharpe_ratio") is not None else "N/A")
k7.metric("XIRR (Money-Weighted)", f"{res['xirr']*100:.2f}%" if res.get("xirr") is not None else "N/A")

ch1, ch2 = st.columns([1.0, 1.8])
with ch1:
    st.plotly_chart(allocation_pie_chart(weights, "Allocation Breakdown"), use_container_width=True)
with ch2:
    plot_df = res["history"][["portfolio_value", "total_contributions"]].rename(
        columns={"portfolio_value": "Portfolio Value", "total_contributions": "Total Contributions"}
    )
    st.plotly_chart(line_chart(plot_df, "Historical Hypothetical Portfolio Growth", "Value (₹)"), use_container_width=True)

# Save / Load Scenarios
st.subheader("Save or Load Scenario")
sc1, sc2 = st.columns(2)
with sc1:
    scen_name = st.text_input("Scenario Name", value="Balanced Goal Portfolio")
    if st.button("Save Current Scenario to SQLite", type="primary"):
        db.save_scenario(
            {
                "scenario_name": scen_name.strip() or "Balanced Goal Portfolio",
                "goal_name": st.session_state["goal_name"],
                "initial_savings": init_inv,
                "monthly_contribution": monthly_sip,
                "duration_years": st.session_state["duration_years"],
                "goal_amount": st.session_state["goal_amount"],
                "target_in_todays_money": st.session_state["target_in_todays_money"],
                "inflation_pct": st.session_state["inflation_pct"],
                "fd_rate_pct": fd_rate,
                "weight_nifty": w_nifty,
                "weight_gold": w_gold,
                "weight_silver": w_silver,
                "weight_fd": w_fd,
                "rebalance_freq": rebalance_freq,
                "n_simulations": st.session_state["n_simulations"],
                "random_seed": st.session_state["random_seed"],
                "hist_volatility_pct": round((res["annualized_volatility"] or 0) * 100, 2),
                "hist_max_drawdown_pct": round((res["max_drawdown"] or 0) * 100, 2),
            }
        )
        st.success(f"Saved scenario '{scen_name}' to SQLite.")

with sc2:
    saved_df = db.get_saved_scenarios()
    if not saved_df.empty:
        load_choice = st.selectbox("Load Saved Scenario", options=saved_df["scenario_name"].tolist())
        if st.button("Load Selected Scenario"):
            row = saved_df[saved_df["scenario_name"] == load_choice].iloc[0]
            st.session_state["weights"] = {
                "NIFTY50": float(row["weight_nifty"]),
                "GOLD": float(row["weight_gold"]),
                "SILVER": float(row["weight_silver"]),
                "FD": float(row["weight_fd"]),
            }
            st.session_state["current_savings"] = float(row["initial_savings"])
            st.session_state["monthly_contribution"] = float(row["monthly_contribution"])
            st.session_state["fd_rate_pct"] = float(row["fd_rate_pct"])
            st.rerun()

with st.expander("Diversification & Risk-Return Trade-Offs"):
    st.markdown(
        "- **Diversification:** Combining assets with low or negative historical correlation can reduce portfolio volatility.\n"
        "- **Concentration Risk:** Heavy allocation to a single volatile asset increases drawdown exposure.\n"
        "- **No Universal Best Portfolio:** Appropriate allocations depend on horizon, liquidity needs, and risk tolerance."
    )

render_footer_disclaimer()
