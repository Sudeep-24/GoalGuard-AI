"""Page 2: Asset Analytics."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import bar_comparison_chart, drawdown_chart, line_chart, return_histogram
from src.metrics import (
    annual_returns_table,
    drawdown_series,
    normalized_growth,
    rolling_returns,
    rolling_volatility,
    simple_returns,
    summarize_asset,
)
from src.ui_helpers import (
    get_db,
    load_wide_prices,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Asset Analytics",
    "Deep-dive return, risk, drawdown, moving average, and multi-asset aligned comparison.",
    is_demo,
)

db, _ = get_db()
wide = load_wide_prices(is_demo=is_demo, frequency="monthly")
assets_meta = db.get_assets(is_demo=is_demo).set_index("asset_code")

if wide.empty:
    st.warning("No asset data available.")
    st.stop()

col1, col2 = st.columns([1.2, 2.0])
with col1:
    selected_asset = st.selectbox("Select Primary Asset", options=list(wide.columns))
with col2:
    compare_assets = st.multiselect(
        "Compare Multiple Assets (Aligned Overlapping Dates)",
        options=list(wide.columns),
        default=list(wide.columns),
    )

ser = wide[selected_asset].dropna()
min_d, max_d = ser.index.min().date(), ser.index.max().date()
d_range = st.date_input("Filter Date Range", value=(min_d, max_d), min_value=min_d, max_value=max_d)
if isinstance(d_range, tuple) and len(d_range) == 2:
    ser = ser.loc[(ser.index >= pd.Timestamp(d_range[0])) & (ser.index <= pd.Timestamp(d_range[1]))]

if selected_asset in assets_meta.index:
    meta = assets_meta.loc[selected_asset]
    st.caption(
        f"**Unit:** {meta['unit']} | **Frequency:** {meta['frequency']} | "
        f"**Basis:** {meta['price_basis']} | **Source:** {meta['source_name']}"
    )

stats = summarize_asset(ser, frequency="monthly")

m1, m2, m3, m4, m5, m6 = st.columns(6)
m1.metric("Start Value", f"{stats['start_value']:,.2f}" if stats["start_value"] else "N/A")
m2.metric("End Value", f"{stats['end_value']:,.2f}" if stats["end_value"] else "N/A")
m3.metric("Total Return", f"{stats['total_return']*100:.2f}%" if stats["total_return"] is not None else "N/A")
m4.metric("CAGR", f"{stats['cagr']*100:.2f}%" if stats["cagr"] is not None else "N/A")
m5.metric("Ann. Volatility", f"{stats['annualized_volatility']*100:.2f}%" if stats["annualized_volatility"] is not None else "N/A")
m6.metric("Max Drawdown", f"{stats['max_drawdown']*100:.2f}%" if stats["max_drawdown"] is not None else "N/A")

b1, b2, b3, b4 = st.columns(4)
b1.metric("Best Month", f"{stats['best_period']*100:.2f}%" if stats["best_period"] is not None else "N/A", delta=stats["best_period_date"])
b2.metric("Worst Month", f"{stats['worst_period']*100:.2f}%" if stats["worst_period"] is not None else "N/A", delta=stats["worst_period_date"])
b3.metric("Best Year", f"{stats['best_year']*100:.2f}%" if stats["best_year"] is not None else "N/A", delta=str(stats["best_year_label"] or ""))
b4.metric("Worst Year", f"{stats['worst_year']*100:.2f}%" if stats["worst_year"] is not None else "N/A", delta=str(stats["worst_year_label"] or ""))

r1, r2, r3, r4, r5 = st.columns(5)
r1.metric("Sharpe Ratio", f"{stats['sharpe_ratio']:.2f}" if stats.get("sharpe_ratio") is not None else "N/A")
r2.metric("Sortino Ratio", f"{stats['sortino_ratio']:.2f}" if stats.get("sortino_ratio") is not None else "N/A")
r3.metric("Calmar Ratio", f"{stats['calmar_ratio']:.2f}" if stats.get("calmar_ratio") is not None else "N/A")
r4.metric("Monthly VaR (95%)", f"{stats['var_95']*100:.2f}%" if stats.get("var_95") is not None else "N/A")
r5.metric("Monthly CVaR (95%)", f"{stats['cvar_95']*100:.2f}%" if stats.get("cvar_95") is not None else "N/A")

# Moving averages & Price history
price_df = pd.DataFrame({selected_asset: ser})
if len(ser) >= 6:
    price_df["6M Moving Avg"] = ser.rolling(6).mean()
if len(ser) >= 12:
    price_df["12M Moving Avg"] = ser.rolling(12).mean()

c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(line_chart(price_df, f"{selected_asset} Price & Moving Averages", "Price / Index"), use_container_width=True)
with c2:
    rets = simple_returns(ser)
    st.plotly_chart(return_histogram(pd.DataFrame({selected_asset: rets}), f"{selected_asset} Monthly Return Histogram (%)"), use_container_width=True)

c3, c4 = st.columns(2)
with c3:
    ann_tbl = annual_returns_table(ser)
    if not ann_tbl.empty:
        ann_tbl["Return (%)"] = ann_tbl["Return"] * 100.0
        st.plotly_chart(bar_comparison_chart(ann_tbl, "Year", ["Return (%)"], f"{selected_asset} Calendar Year Returns (%)", "Return (%)"), use_container_width=True)
with c4:
    dd = pd.DataFrame({selected_asset: drawdown_series(ser)})
    st.plotly_chart(drawdown_chart(dd, f"{selected_asset} Drawdown History (%)"), use_container_width=True)

c5, c6 = st.columns(2)
with c5:
    rv = rolling_volatility(simple_returns(ser), window=6) * 100.0
    if not rv.empty:
        st.plotly_chart(line_chart(pd.DataFrame({"6M Rolling Vol (%)": rv}), f"{selected_asset} 6-Month Rolling Volatility (%)", "Volatility (%)", ".2f"), use_container_width=True)
with c6:
    rr = rolling_returns(ser, window=12) * 100.0
    if not rr.empty:
        st.plotly_chart(line_chart(pd.DataFrame({"12M Rolling Return (%)": rr}), f"{selected_asset} 12-Month Rolling Return (%)", "Return (%)", ".2f"), use_container_width=True)

# Multi-asset aligned comparison
if len(compare_assets) >= 2:
    st.subheader("Aligned Multi-Asset Comparison")
    aligned = wide[compare_assets].dropna(how="any")
    if len(aligned) >= 2:
        norm_cmp = pd.DataFrame({c: normalized_growth(aligned[c]) for c in aligned.columns})
        st.plotly_chart(
            line_chart(
                norm_cmp,
                f"Growth of ₹1,00,000 ({aligned.index[0].strftime('%Y-%m-%d')} to {aligned.index[-1].strftime('%Y-%m-%d')})",
                "Value (₹)",
            ),
            use_container_width=True,
        )
    else:
        st.info("Fewer than 2 overlapping observations for the selected asset combination.")

with st.expander("Metric Definitions in Plain Language"):
    st.markdown(
        "- **CAGR (Compound Annual Growth Rate):** The steady annual growth rate that takes an asset from its start value to its end value.\n"
        "- **Annualized Volatility:** Standard deviation of monthly returns scaled by √12, measuring how widely returns fluctuate.\n"
        "- **Maximum Drawdown:** Largest peak-to-trough percentage drop observed in the selected period.\n"
        "- **Moving Average:** Average price over the trailing 6 or 12 months to smooth short-term noise."
    )

render_footer_disclaimer()
