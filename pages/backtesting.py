"""Page 6: Historical Backtesting."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.backtesting import run_backtest
from src.charts import drawdown_chart, line_chart
from src.ui_helpers import (
    load_wide_prices,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Historical Backtesting",
    "Compare two portfolios against a benchmark strictly within the selected historical window (no look-ahead bias).",
    is_demo,
)

wide = load_wide_prices(is_demo=is_demo, frequency="monthly")
if wide.empty:
    st.warning("No monthly price data available.")
    st.stop()

min_dt, max_dt = wide.index.min().date(), wide.index.max().date()
c1, c2, c3, c4 = st.columns(4)
start_d = c1.date_input("Start Date", value=min_dt, min_value=min_dt, max_value=max_dt)
end_d = c2.date_input("End Date", value=max_dt, min_value=min_dt, max_value=max_dt)
init_inv = c3.number_input("Initial Investment (₹)", min_value=0.0, value=100_000.0, step=25_000.0)
monthly_c = c4.number_input("Monthly Contribution (₹)", min_value=0.0, value=5_000.0, step=1_000.0)

c5, c6, c7, c8, c9 = st.columns(5)
benchmark = c5.selectbox("Benchmark Asset", options=list(wide.columns), index=0)
rebal = c6.selectbox("Rebalancing Frequency", options=["Annual", "Quarterly", "Monthly", "None"], index=0)
fd_rate = c7.number_input("Assumed FD Rate (% p.a.)", min_value=0.0, max_value=15.0, value=float(st.session_state["fd_rate_pct"]), step=0.25)
fee_pct = c8.number_input("Annual Fee / Expense (% p.a.)", min_value=0.0, max_value=5.0, value=0.0, step=0.1)
tax_pct = c9.number_input("Est. Tax on Gains (%)", min_value=0.0, max_value=40.0, value=0.0, step=2.5)

col_a, col_b = st.columns(2)
with col_a:
    st.markdown("**Portfolio A Weights (%)**")
    a1, a2, a3, a4 = st.columns(4)
    wa_n = a1.number_input("A: Nifty", 0.0, 100.0, 60.0, 5.0)
    wa_g = a2.number_input("A: Gold", 0.0, 100.0, 20.0, 5.0)
    wa_s = a3.number_input("A: Silver", 0.0, 100.0, 0.0, 5.0)
    wa_f = a4.number_input("A: FD", 0.0, 100.0, 20.0, 5.0)
with col_b:
    st.markdown("**Portfolio B Weights (%)**")
    b1, b2, b3, b4 = st.columns(4)
    wb_n = b1.number_input("B: Nifty", 0.0, 100.0, 30.0, 5.0)
    wb_g = b2.number_input("B: Gold", 0.0, 100.0, 30.0, 5.0)
    wb_s = b3.number_input("B: Silver", 0.0, 100.0, 10.0, 5.0)
    wb_f = b4.number_input("B: FD", 0.0, 100.0, 30.0, 5.0)

pa = {"NIFTY50": wa_n, "GOLD": wa_g, "SILVER": wa_s, "FD": wa_f}
pb = {"NIFTY50": wb_n, "GOLD": wb_g, "SILVER": wb_s, "FD": wb_f}

try:
    bt = run_backtest(
        wide_prices=wide,
        start_date=str(start_d),
        end_date=str(end_d),
        portfolio_a_weights=pa,
        portfolio_b_weights=pb,
        benchmark_asset=benchmark,
        initial_investment=init_inv,
        monthly_contribution=monthly_c,
        fd_annual_rate_pct=fd_rate,
        rebalance_freq=rebal,
        annual_fee_pct=fee_pct,
        tax_on_gains_pct=tax_pct,
    )
except ValueError as exc:
    st.error(str(exc))
    st.stop()

res_a = bt["portfolio_a"]
res_b = bt["portfolio_b"]
bench = bt["benchmark"]

summary_rows = [
    {
        "Strategy": "Portfolio A",
        "Ending Value (₹)": round(res_a["ending_value"], 0),
        "Total Contributions (₹)": round(res_a["total_contributions"], 0),
        "Investment Gain (₹)": round(res_a["investment_gains"], 0),
        "TWR Ann. Return (%)": round((res_a["twr_cagr"] or 0) * 100, 2),
        "XIRR (%)": round((res_a["xirr"] or 0) * 100, 2) if res_a.get("xirr") is not None else None,
        "Sharpe": round(res_a["sharpe_ratio"], 2) if res_a.get("sharpe_ratio") is not None else None,
        "Ann. Volatility (%)": round((res_a["annualized_volatility"] or 0) * 100, 2),
        "Max Drawdown (%)": round((res_a["max_drawdown"] or 0) * 100, 2),
    }
]
if res_b:
    summary_rows.append(
        {
            "Strategy": "Portfolio B",
            "Ending Value (₹)": round(res_b["ending_value"], 0),
            "Total Contributions (₹)": round(res_b["total_contributions"], 0),
            "Investment Gain (₹)": round(res_b["investment_gains"], 0),
            "TWR Ann. Return (%)": round((res_b["twr_cagr"] or 0) * 100, 2),
            "XIRR (%)": round((res_b["xirr"] or 0) * 100, 2) if res_b.get("xirr") is not None else None,
            "Sharpe": round(res_b["sharpe_ratio"], 2) if res_b.get("sharpe_ratio") is not None else None,
            "Ann. Volatility (%)": round((res_b["annualized_volatility"] or 0) * 100, 2),
            "Max Drawdown (%)": round((res_b["max_drawdown"] or 0) * 100, 2),
        }
    )
if bench:
    summary_rows.append(
        {
            "Strategy": f"Benchmark ({benchmark})",
            "Ending Value (₹)": round(bench["ending_value"], 0),
            "Total Contributions (₹)": round(bench["total_contributions"], 0),
            "Investment Gain (₹)": round(bench["investment_gains"], 0),
            "TWR Ann. Return (%)": round((bench["twr_cagr"] or 0) * 100, 2),
            "XIRR (%)": round((bench["xirr"] or 0) * 100, 2) if bench.get("xirr") is not None else None,
            "Sharpe": round(bench["sharpe_ratio"], 2) if bench.get("sharpe_ratio") is not None else None,
            "Ann. Volatility (%)": round((bench["annualized_volatility"] or 0) * 100, 2),
            "Max Drawdown (%)": round((bench["max_drawdown"] or 0) * 100, 2),
        }
    )

st.dataframe(pd.DataFrame(summary_rows), use_container_width=True, hide_index=True)

val_df = pd.DataFrame(
    {
        "Portfolio A": res_a["history"]["portfolio_value"],
        "Contributions": res_a["history"]["total_contributions"],
    }
)
if res_b:
    val_df["Portfolio B"] = res_b["history"]["portfolio_value"]
if bench:
    val_df[f"Benchmark ({benchmark})"] = bench["history"]["portfolio_value"]

c_ch1, c_ch2 = st.columns(2)
with c_ch1:
    st.plotly_chart(line_chart(val_df, "Backtest Portfolio Value vs. Contributions & Benchmark", "Value (₹)"), use_container_width=True)
with c_ch2:
    dd_df = pd.DataFrame({"Portfolio A": res_a["drawdown"]})
    if res_b:
        dd_df["Portfolio B"] = res_b["drawdown"]
    if bench:
        dd_df[f"Benchmark ({benchmark})"] = bench["drawdown"]
    st.plotly_chart(drawdown_chart(dd_df, "Time-Weighted Drawdown History (%)"), use_container_width=True)

with st.expander("Backtesting Methodology & Limitations"):
    for k, v in bt["documentation"].items():
        st.markdown(f"- **{k.replace('_', ' ').title()}:** {v}")

render_footer_disclaimer()
