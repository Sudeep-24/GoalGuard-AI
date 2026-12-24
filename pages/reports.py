"""Page 11: Downloadable Reports."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.metrics import summarize_asset
from src.report_generator import generate_pdf_report
from src.ui_helpers import (
    get_db,
    load_wide_prices,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Reports & Exports",
    "Generate professional PDF research reports and download cleaned CSV datasets and scenario summaries.",
    is_demo,
)

db, _ = get_db()
wide = load_wide_prices(is_demo=is_demo, frequency="monthly")
sources_df = db.get_dataset_sources(is_demo=is_demo)
scenarios_df = db.get_saved_scenarios()

summary_rows = []
for col in wide.columns:
    s = wide[col].dropna()
    if len(s) >= 2:
        st_c = summarize_asset(s, frequency="monthly")
        summary_rows.append(
            {
                "Asset": col,
                "Coverage": f"{s.index[0].strftime('%Y-%m')} to {s.index[-1].strftime('%Y-%m')}",
                "Total Return (%)": round((st_c["total_return"] or 0) * 100, 2),
                "Ann. Vol (%)": round((st_c["annualized_volatility"] or 0) * 100, 2),
                "Max DD (%)": round((st_c["max_drawdown"] or 0) * 100, 2),
            }
        )
summary_df = pd.DataFrame(summary_rows)

goal_info = {
    "goal_name": st.session_state["goal_name"],
    "current_savings": st.session_state["current_savings"],
    "monthly_contribution": st.session_state["monthly_contribution"],
    "duration_years": st.session_state["duration_years"],
    "goal_amount": st.session_state["goal_amount"],
    "inflation_pct": st.session_state["inflation_pct"],
    "fd_rate_pct": st.session_state["fd_rate_pct"],
}

st.subheader("1. Download PDF Research Report")
pdf_bytes = generate_pdf_report(
    goal_info=goal_info,
    allocation=st.session_state["weights"],
    asset_summary_df=summary_df,
    mc_result=st.session_state["last_mc_result"],
    data_mode_label="Simulated demo data" if is_demo else "Real historical data",
    sources_df=sources_df,
)
st.download_button(
    label="Download GoalGuard AI PDF Report",
    data=pdf_bytes,
    file_name="GoalGuard_AI_Research_Report.pdf",
    mime="application/pdf",
    type="primary",
)

st.subheader("2. Download CSV Exports")
c1, c2, c3 = st.columns(3)
with c1:
    st.download_button(
        label="Historical Prices (CSV)",
        data=wide.to_csv().encode("utf-8"),
        file_name="goalguard_historical_monthly_prices.csv",
        mime="text/csv",
    )
with c2:
    if not scenarios_df.empty:
        st.download_button(
            label="Saved Scenarios Summary (CSV)",
            data=scenarios_df.to_csv(index=False).encode("utf-8"),
            file_name="goalguard_saved_scenarios.csv",
            mime="text/csv",
        )
    else:
        st.caption("Save a scenario to export Scenario Summary CSV.")
with c3:
    mc = st.session_state["last_mc_result"]
    if mc:
        st.download_button(
            label="Monte Carlo Percentile Fan (CSV)",
            data=mc["fan_df"].to_csv(index=False).encode("utf-8"),
            file_name="goalguard_monte_carlo_summary.csv",
            mime="text/csv",
        )
    else:
        st.caption("Run Monte Carlo Simulation to export Simulation CSV.")

render_footer_disclaimer()
