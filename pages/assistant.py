"""Page 9: AI Research Assistant."""

from __future__ import annotations

import streamlit as st

from src.assistant import answer_research_question
from src.charts import line_chart
from src.ui_helpers import (
    get_db,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "GoalGuard Research Assistant",
    "Ask analytical questions backed directly by SQLite historical data, session simulations, and deterministic calculations.",
    is_demo,
)

db, _ = get_db()

col_opt1, col_opt2 = st.columns([2, 1])
with col_opt1:
    st.caption(
        "Sample prompts: *'How did gold compare with Nifty 50?'* | *'Which asset had the highest historical volatility?'* | "
        "*'What was silver's worst year?'* | *'How does inflation affect my goal?'* | *'Explain my Monte Carlo results'* | "
        "*'How much additional monthly saving would reduce my shortfall?'*"
    )
with col_opt2:
    use_ollama = st.checkbox(
        "Enhance with Local Ollama (Optional)",
        value=False,
        help="Uses local Ollama at localhost:11434 if running; falls back cleanly to local deterministic engine.",
    )

# Quick sample buttons
q_cols = st.columns(4)
quick_prompts = [
    "How did gold compare with Nifty 50?",
    "Which asset had the highest historical volatility?",
    "What was silver's worst year?",
    "How does inflation affect my goal?",
]
clicked_prompt = None
for idx, qp in enumerate(quick_prompts):
    if q_cols[idx].button(qp, use_container_width=True):
        clicked_prompt = qp

for msg in st.session_state["chat_history"]:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        if msg.get("table") is not None:
            st.dataframe(msg["table"], use_container_width=True, hide_index=True)
        if msg.get("chart_df") is not None:
            st.plotly_chart(line_chart(msg["chart_df"], "Normalized Growth (₹1,00,000)", "Value (₹)"), use_container_width=True)

user_input = st.chat_input("Ask GoalGuard Research Assistant...")
active_query = clicked_prompt or user_input

if active_query:
    st.session_state["chat_history"].append({"role": "user", "content": active_query})
    with st.chat_message("user"):
        st.markdown(active_query)

    session_ctx = {
        "goal_amount": st.session_state["goal_amount"],
        "current_savings": st.session_state["current_savings"],
        "monthly_contribution": st.session_state["monthly_contribution"],
        "duration_years": st.session_state["duration_years"],
        "inflation_pct": st.session_state["inflation_pct"],
        "expected_return_pct": st.session_state["expected_return_pct"],
        "last_mc_result": st.session_state["last_mc_result"],
    }
    resp = answer_research_question(
        active_query, db=db, is_demo=is_demo, session_context=session_ctx, use_ollama=use_ollama
    )
    with st.chat_message("assistant"):
        st.markdown(resp["answer"])
        if resp["table"] is not None:
            st.dataframe(resp["table"], use_container_width=True, hide_index=True)
        if resp["chart_df"] is not None:
            st.plotly_chart(line_chart(resp["chart_df"], "Normalized Growth (₹1,00,000)", "Value (₹)"), use_container_width=True)

    st.session_state["chat_history"].append(
        {
            "role": "assistant",
            "content": resp["answer"],
            "table": resp["table"],
            "chart_df": resp["chart_df"],
        }
    )

render_footer_disclaimer()
