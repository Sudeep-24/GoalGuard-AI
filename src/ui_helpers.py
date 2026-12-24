"""Shared Streamlit UI styling, session state, and cached data helpers."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.data_loader import ensure_database_initialized
from src.database import DatabaseManager

CUSTOM_CSS = """
<style>
    .stApp {
        background-color: #F8FAFC;
        color: #0F172A;
    }
    section[data-testid="stSidebar"] {
        background-color: #0F172A;
        color: #F8FAFC;
    }
    section[data-testid="stSidebar"] * {
        color: #E2E8F0;
    }
    section[data-testid="stSidebar"] .stSelectbox label,
    section[data-testid="stSidebar"] .stRadio label {
        color: #CBD5E1 !important;
    }
    section[data-testid="stSidebar"] [data-baseweb="select"] > div {
        background-color: #1E293B;
        color: #F8FAFC;
        border-color: #334155;
    }
    .gg-header {
        background: linear-gradient(135deg, #0F172A 0%, #1E293B 100%);
        color: #FFFFFF;
        padding: 1.1rem 1.4rem;
        border-radius: 10px;
        border-left: 5px solid #0D9488;
        margin-bottom: 1.1rem;
    }
    .gg-header h1 {
        margin: 0;
        font-size: 1.55rem;
        font-weight: 700;
        color: #FFFFFF;
    }
    .gg-header p {
        margin: 0.25rem 0 0 0;
        font-size: 0.9rem;
        color: #CBD5E1;
    }
    .gg-badge-real {
        display: inline-block;
        background-color: #0D9488;
        color: #FFFFFF;
        padding: 0.25rem 0.7rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    .gg-badge-demo {
        display: inline-block;
        background-color: #D97706;
        color: #FFFFFF;
        padding: 0.25rem 0.7rem;
        border-radius: 999px;
        font-size: 0.78rem;
        font-weight: 600;
    }
    div[data-testid="stMetric"] {
        background-color: #FFFFFF;
        border: 1px solid #E2E8F0;
        border-top: 3px solid #0D9488;
        padding: 0.75rem 0.9rem;
        border-radius: 8px;
        box-shadow: 0 1px 2px rgba(15, 23, 42, 0.04);
    }
    div[data-testid="stMetricValue"] {
        font-size: 1.35rem !important;
    }
    .gg-disclaimer {
        font-size: 0.78rem;
        color: #64748B;
        border-top: 1px solid #E2E8F0;
        padding-top: 0.65rem;
        margin-top: 1.5rem;
    }
</style>
"""


@st.cache_resource
def get_db() -> tuple[DatabaseManager, bool]:
    """Initialize and cache the DatabaseManager and real-data flag."""
    return ensure_database_initialized()


@st.cache_data(ttl=300)
def load_wide_prices(is_demo: bool, frequency: str = "monthly") -> pd.DataFrame:
    """Load wide price DataFrame from SQLite."""
    db, _ = get_db()
    return db.get_wide_prices(frequency=frequency, is_demo=is_demo)


@st.cache_data(ttl=300)
def load_inflation(is_demo: bool) -> pd.DataFrame:
    """Load annual inflation history from SQLite."""
    db, _ = get_db()
    return db.get_inflation_history(is_demo=is_demo)


@st.cache_data(ttl=300)
def load_fd_rates(is_demo: bool) -> pd.DataFrame:
    """Load FD rate offers from SQLite."""
    db, _ = get_db()
    return db.get_fd_rates(is_demo=is_demo)


def init_session_state() -> None:
    """Initialize shared session state defaults across pages."""
    defaults = {
        "data_mode": "Real historical data",
        "goal_name": "House Purchase",
        "current_savings": 500_000.0,
        "goal_amount": 2_000_000.0,
        "monthly_contribution": 10_000.0,
        "duration_years": 7,
        "inflation_pct": 5.0,
        "fd_rate_pct": 6.5,
        "expected_return_pct": 9.0,
        "target_in_todays_money": True,
        "weights": {"NIFTY50": 50.0, "GOLD": 25.0, "SILVER": 5.0, "FD": 20.0},
        "rebalance_freq": "Annual",
        "n_simulations": 5000,
        "random_seed": 42,
        "last_mc_result": None,
        "chat_history": [],
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v


def render_sidebar_status() -> bool:
    """Render data status indicator and mode selector in sidebar; returns is_demo."""
    db, has_real = get_db()
    st.sidebar.markdown("### GoalGuard AI")
    st.sidebar.caption("Financial Goal & Investment Analytics")

    options = ["Real historical data", "Simulated demo data"] if has_real else ["Simulated demo data"]
    if st.session_state["data_mode"] not in options:
        st.session_state["data_mode"] = options[0]

    selected_mode = st.sidebar.radio(
        "Active Dataset Mode",
        options=options,
        index=options.index(st.session_state["data_mode"]),
        help="Switch between verified historical datasets and reproducible synthetic demo data.",
    )
    st.session_state["data_mode"] = selected_mode
    is_demo = selected_mode == "Simulated demo data"

    latest_date = db.get_latest_observation_date(is_demo=is_demo) or "N/A"
    badge_cls = "gg-badge-demo" if is_demo else "gg-badge-real"
    st.sidebar.markdown(
        f'<span class="{badge_cls}">{selected_mode}</span><br/>'
        f'<small style="color:#94A3B8;">Latest observation: {latest_date}</small>',
        unsafe_allow_html=True,
    )
    st.sidebar.markdown("---")
    return is_demo


def render_page_header(title: str, subtitle: str, is_demo: bool) -> None:
    """Render a consistent fintech header banner and data status indicator."""
    st.markdown(CUSTOM_CSS, unsafe_allow_html=True)
    db, _ = get_db()
    latest_date = db.get_latest_observation_date(is_demo=is_demo) or "N/A"
    mode_label = "Simulated demo data" if is_demo else "Real historical data"
    badge_cls = "gg-badge-demo" if is_demo else "gg-badge-real"
    st.markdown(
        f"""
        <div class="gg-header">
            <div style="display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:8px;">
                <div>
                    <h1>{title}</h1>
                    <p>{subtitle}</p>
                </div>
                <div style="text-align:right;">
                    <span class="{badge_cls}">{mode_label}</span>
                    <div style="font-size:0.78rem; color:#CBD5E1; margin-top:4px;">Latest Observation: {latest_date}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )


def render_footer_disclaimer() -> None:
    """Render standard educational disclaimer."""
    st.markdown(
        '<div class="gg-disclaimer">'
        "<strong>Educational Disclaimer:</strong> GoalGuard AI is an educational financial research and "
        "simulation platform. Historical performance does not predict future returns. Nothing in this "
        "application constitutes licensed financial advice or a guarantee of investment outcomes."
        "</div>",
        unsafe_allow_html=True,
    )
