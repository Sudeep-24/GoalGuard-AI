"""Main Streamlit entry point for GoalGuard AI."""

from __future__ import annotations

import streamlit as st

from src.ui_helpers import init_session_state

st.set_page_config(
    page_title="GoalGuard AI | Financial Goal & Investment Analytics",
    page_icon=":material/analytics:",
    layout="wide",
    initial_sidebar_state="expanded",
)

init_session_state()

pages = [
    st.Page("pages/overview.py", title="Overview Dashboard", icon=":material/dashboard:"),
    st.Page("pages/asset_analytics.py", title="Asset Analytics", icon=":material/show_chart:"),
    st.Page("pages/goal_planner.py", title="Financial Goal Planner", icon=":material/flag:"),
    st.Page("pages/portfolio_simulator.py", title="Portfolio Simulator", icon=":material/pie_chart:"),
    st.Page("pages/monte_carlo.py", title="Monte Carlo Simulation", icon=":material/scatter_plot:"),
    st.Page("pages/backtesting.py", title="Historical Backtesting", icon=":material/history:"),
    st.Page("pages/inflation_analysis.py", title="Inflation Analysis", icon=":material/trending_up:"),
    st.Page("pages/fd_calculator.py", title="Fixed Deposit Calculator", icon=":material/account_balance:"),
    st.Page("pages/assistant.py", title="AI Research Assistant", icon=":material/chat:"),
    st.Page("pages/scenario_comparison.py", title="Scenario Comparison", icon=":material/compare:"),
    st.Page("pages/reports.py", title="Reports", icon=":material/picture_as_pdf:"),
    st.Page("pages/dataset_manager.py", title="Dataset Manager", icon=":material/storage:"),
]

pg = st.navigation(pages)
pg.run()
