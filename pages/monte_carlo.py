"""Page 5: Monte Carlo Simulation."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import final_wealth_histogram, line_chart, monte_carlo_fan_chart
from src.portfolio import validate_weights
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
    "Monte Carlo Simulation",
    "Reproducible aligned historical monthly block-bootstrap wealth simulations (default 5,000 paths).",
    is_demo,
)

db, _ = get_db()
wide = load_wide_prices(is_demo=is_demo, frequency="monthly")
if wide.empty:
    st.warning("No monthly price data available.")
    st.stop()

with st.form("mc_form"):
    c1, c2, c3 = st.columns(3)
    with c1:
        init_inv = st.number_input("Initial Investment (₹)", min_value=0.0, value=float(st.session_state["current_savings"]), step=25_000.0)
        monthly_contrib = st.number_input("Monthly Contribution (₹)", min_value=0.0, value=float(st.session_state["monthly_contribution"]), step=1_000.0)
        goal_amt = st.number_input("Goal Amount (₹)", min_value=1_000.0, value=float(st.session_state["goal_amount"]), step=50_000.0)
    with c2:
        horizon_yrs = st.number_input("Time Horizon (Years)", min_value=1, max_value=50, value=int(st.session_state["duration_years"]), step=1)
        inf_pct = st.number_input("Inflation Assumption (% p.a.)", min_value=0.0, max_value=25.0, value=float(st.session_state["inflation_pct"]), step=0.25)
        fd_pct = st.number_input("FD Rate Assumption (% p.a.)", min_value=0.0, max_value=15.0, value=float(st.session_state["fd_rate_pct"]), step=0.25)
    with c3:
        n_sims = st.number_input("Number of Simulations", min_value=500, max_value=20000, value=int(st.session_state["n_simulations"]), step=500)
        seed = st.number_input("Random Seed", min_value=0, max_value=999999, value=int(st.session_state["random_seed"]), step=1)
        target_todays = st.checkbox("Target is in Today's Money (Inflate Goal)", value=bool(st.session_state["target_in_todays_money"]))

    st.markdown("**Portfolio Weights (must sum to 100%)**")
    w1, w2, w3, w4 = st.columns(4)
    wn = w1.number_input("Nifty 50 (%)", 0.0, 100.0, float(st.session_state["weights"]["NIFTY50"]), 5.0)
    wg = w2.number_input("Gold (%)", 0.0, 100.0, float(st.session_state["weights"]["GOLD"]), 5.0)
    ws = w3.number_input("Silver (%)", 0.0, 100.0, float(st.session_state["weights"]["SILVER"]), 5.0)
    wf = w4.number_input("FD (%)", 0.0, 100.0, float(st.session_state["weights"]["FD"]), 5.0)

    run_btn = st.form_submit_button("Run Monte Carlo Simulation", type="primary")

weights = {"NIFTY50": wn, "GOLD": wg, "SILVER": ws, "FD": wf}

if run_btn or st.session_state["last_mc_result"] is None:
    try:
        validate_weights(weights)
    except ValueError as exc:
        st.error(str(exc))
        st.stop()

    st.session_state["current_savings"] = init_inv
    st.session_state["monthly_contribution"] = monthly_contrib
    st.session_state["goal_amount"] = goal_amt
    st.session_state["duration_years"] = int(horizon_yrs)
    st.session_state["inflation_pct"] = inf_pct
    st.session_state["fd_rate_pct"] = fd_pct
    st.session_state["n_simulations"] = int(n_sims)
    st.session_state["random_seed"] = int(seed)
    st.session_state["target_in_todays_money"] = target_todays
    st.session_state["weights"] = weights

    with st.spinner(f"Running {int(n_sims):,} block-bootstrap paths..."):
        mc_res = run_monte_carlo_simulation(
            wide_prices=wide,
            weights_pct=weights,
            initial_investment=init_inv,
            monthly_contribution=monthly_contrib,
            goal_amount=goal_amt,
            horizon_years=int(horizon_yrs),
            inflation_pct=inf_pct,
            fd_rate_pct=fd_pct,
            n_simulations=int(n_sims),
            random_seed=int(seed),
            rebalance_freq=st.session_state["rebalance_freq"],
            target_in_todays_money=target_todays,
        )
        st.session_state["last_mc_result"] = mc_res
        db.log_simulation_run(
            {
                "scenario_name": st.session_state.get("goal_name", "Ad-hoc"),
                "n_simulations": int(n_sims),
                "horizon_years": int(horizon_yrs),
                "initial_savings": init_inv,
                "monthly_contribution": monthly_contrib,
                "goal_amount": mc_res["effective_goal"],
                "weights": weights,
                "inflation_pct": inf_pct,
                "fd_rate_pct": fd_pct,
                "random_seed": int(seed),
                "median_final_value": mc_res["median"],
                "p10_final_value": mc_res["p10"],
                "p90_final_value": mc_res["p90"],
                "goal_attainment_pct": mc_res["goal_attainment_pct"],
                "prob_below_contributions_pct": mc_res["prob_below_contributions_pct"],
                "data_mode": "demo" if is_demo else "real",
            }
        )

mc = st.session_state["last_mc_result"]
if mc:
    if mc["warning"]:
        st.warning(mc["warning"])

    k1, k2, k3 = st.columns(3)
    k1.metric("Median Final Value", f"₹{mc['median']:,.0f}")
    k2.metric("10th Percentile", f"₹{mc['p10']:,.0f}")
    k3.metric("90th Percentile", f"₹{mc['p90']:,.0f}")

    k4, k5, k6 = st.columns(3)
    k4.metric("Goal Attainment Est.", f"{mc['goal_attainment_pct']:.1f}%")
    k5.metric("Below Contributions Prob.", f"{mc['prob_below_contributions_pct']:.1f}%")
    k6.metric("Effective Future Goal", f"₹{mc['effective_goal']:,.0f}")

    k7, k8, k9 = st.columns(3)
    k7.metric("25th Percentile", f"₹{mc['p25']:,.0f}")
    k8.metric("75th Percentile", f"₹{mc['p75']:,.0f}")
    k9.metric("Median Shortfall (Failed Paths)", f"₹{mc['median_shortfall']:,.0f}")

    c1, c2 = st.columns(2)
    with c1:
        st.plotly_chart(
            monte_carlo_fan_chart(mc["fan_df"], mc["effective_goal"]),
            use_container_width=True,
        )
    with c2:
        st.plotly_chart(
            final_wealth_histogram(
                mc["final_wealth"], mc["effective_goal"], mc["total_contributions"]
            ),
            use_container_width=True,
        )

    # Contribution vs Median Growth chart
    fan = mc["fan_df"].set_index("year")
    cvg = pd.DataFrame(
        {
            "Total Contributions": fan["contributions"],
            "Median Simulated Wealth": fan["p50"],
        }
    )
    st.plotly_chart(
        line_chart(cvg, "Contributions vs. Median Simulated Portfolio Growth", "Value (₹)"),
        use_container_width=True,
    )

    # Save simulation as named scenario
    with st.expander("Save This Simulation as a Scenario"):
        s_name = st.text_input("Scenario Name to Save", value=f"{st.session_state['goal_name']} ({int(wn)}/{int(wg)}/{int(ws)}/{int(wf)})")
        if st.button("Save Simulation Scenario"):
            db.save_scenario(
                {
                    "scenario_name": s_name.strip(),
                    "goal_name": st.session_state["goal_name"],
                    "initial_savings": init_inv,
                    "monthly_contribution": monthly_contrib,
                    "duration_years": int(horizon_yrs),
                    "goal_amount": goal_amt,
                    "target_in_todays_money": target_todays,
                    "inflation_pct": inf_pct,
                    "fd_rate_pct": fd_pct,
                    "weight_nifty": wn,
                    "weight_gold": wg,
                    "weight_silver": ws,
                    "weight_fd": wf,
                    "rebalance_freq": st.session_state["rebalance_freq"],
                    "n_simulations": int(n_sims),
                    "random_seed": int(seed),
                    "median_final_value": mc["median"],
                    "p10_final_value": mc["p10"],
                    "p90_final_value": mc["p90"],
                    "goal_attainment_pct": mc["goal_attainment_pct"],
                }
            )
            st.success(f"Saved '{s_name}' to SQLite.")

    st.info(
        f"**Methodology:** {mc['method']}. Sampling aligned monthly return blocks preserves cross-asset correlations. "
        "Simulated probabilities depend entirely on historical sample characteristics and assumptions, and cannot guarantee future outcomes."
    )

render_footer_disclaimer()
