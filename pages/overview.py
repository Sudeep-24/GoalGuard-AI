"""Page 1: Overview Dashboard."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import (
    bar_comparison_chart,
    correlation_heatmap,
    drawdown_chart,
    line_chart,
    return_histogram,
)
from src.metrics import (
    annual_returns_table,
    correlation_matrix,
    drawdown_series,
    normalized_growth,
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
    "GoalGuard AI — Overview Dashboard",
    "Historical asset performance, risk metrics, correlations, and data-driven observations.",
    is_demo,
)

db, _ = get_db()
wide = load_wide_prices(is_demo=is_demo, frequency="monthly")

if wide.empty:
    st.warning("No monthly price data found. Please import datasets in Dataset Manager.")
    st.stop()

available_assets = list(wide.columns)
col_f1, col_f2, col_f3 = st.columns([1.2, 1.4, 1.0])
with col_f1:
    focus_asset = st.selectbox("Primary KPI Asset", options=available_assets, index=0)
with col_f2:
    min_dt = wide.index.min().date()
    max_dt = wide.index.max().date()
    date_range = st.date_input(
        "Date Range",
        value=(min_dt, max_dt),
        min_value=min_dt,
        max_value=max_dt,
    )
with col_f3:
    include_fd_ref = st.checkbox(
        "Show FD Assumed Scenario (6.5% p.a.)",
        value=True,
        help="Adds a separately labeled hypothetical constant-rate FD benchmark for comparison.",
    )

if isinstance(date_range, tuple) and len(date_range) == 2:
    start_dt, end_dt = pd.Timestamp(date_range[0]), pd.Timestamp(date_range[1])
else:
    start_dt, end_dt = wide.index.min(), wide.index.max()

filtered = wide.loc[(wide.index >= start_dt) & (wide.index <= end_dt)].copy()
focus_series = filtered[focus_asset].dropna()
stats = summarize_asset(focus_series, frequency="monthly")

# KPI Cards (2 clean rows of 3 cards to prevent truncation)
k1, k2, k3 = st.columns(3)
k1.metric("Assets Available", f"{len(available_assets)}")
k2.metric(
    "Data Coverage",
    f"{focus_series.index.min().strftime('%b %Y')} – {focus_series.index.max().strftime('%b %Y')}"
    if not focus_series.empty
    else "N/A",
)
k3.metric("Latest Observation", db.get_latest_observation_date(is_demo=is_demo) or "N/A")

k4, k5, k6 = st.columns(3)
k4.metric(
    f"{focus_asset} Ann. Return",
    f"{stats['cagr']*100:.2f}%" if stats["cagr"] is not None else "N/A",
)
k5.metric(
    f"{focus_asset} Ann. Volatility",
    f"{stats['annualized_volatility']*100:.2f}%"
    if stats["annualized_volatility"] is not None
    else "N/A",
)
k6.metric(
    f"{focus_asset} Max Drawdown",
    f"{stats['max_drawdown']*100:.2f}%" if stats["max_drawdown"] is not None else "N/A",
)

if not is_demo:
    st.info(
        "**Data Basis Note:** Gold & Silver use RBI monthly average Mumbai prices; "
        "Nifty 50 uses month-end closing Price Index values (dividends excluded, not TRI). "
        "Multi-asset comparisons align on overlapping calendar months."
    )

# Chart 1 & 2: Historical Price & Normalized Growth of ₹1,00,000
c1, c2 = st.columns(2)
with c1:
    st.plotly_chart(
        line_chart(filtered, "1. Historical Asset Price / Index Level", "Price / Index"),
        use_container_width=True,
    )
with c2:
    # Align on overlapping dates for fair ₹1,00,000 growth comparison
    aligned = filtered.dropna(how="any")
    if len(aligned) >= 2:
        norm_df = pd.DataFrame({col: normalized_growth(aligned[col]) for col in aligned.columns})
        if include_fd_ref:
            fd_m = (1.0 + st.session_state["fd_rate_pct"] / 100.0) ** (1.0 / 12.0) - 1.0
            norm_df["FD (Assumed Rate)"] = [
                100_000.0 * ((1.0 + fd_m) ** i) for i in range(len(norm_df))
            ]
        st.plotly_chart(
            line_chart(
                norm_df,
                f"2. Normalized Growth of ₹1,00,000 ({aligned.index[0].strftime('%b %Y')}–{aligned.index[-1].strftime('%b %Y')})",
                "Value (₹)",
            ),
            use_container_width=True,
        )
    else:
        st.warning("Fewer than 2 overlapping months across all assets in the selected date range.")

# Chart 3 & 4: Annual Return Comparison & Monthly Return Distribution
c3, c4 = st.columns(2)
with c3:
    ann_frames = []
    for col in filtered.columns:
        t = annual_returns_table(filtered[col].dropna())
        if not t.empty:
            t = t.rename(columns={"Return": col}).set_index("Year") * 100.0
            ann_frames.append(t)
    if ann_frames:
        ann_all = pd.concat(ann_frames, axis=1).reset_index()
        st.plotly_chart(
            bar_comparison_chart(
                ann_all,
                "Year",
                [c for c in filtered.columns if c in ann_all.columns],
                "3. Calendar Year Return Comparison (%)",
                "Return (%)",
            ),
            use_container_width=True,
        )
with c4:
    rets_df = pd.DataFrame({col: simple_returns(filtered[col].dropna()) for col in filtered.columns})
    st.plotly_chart(
        return_histogram(rets_df, "4. Monthly Return Distribution (%)"),
        use_container_width=True,
    )

# Chart 5 & 6: Rolling Volatility & Drawdown
c5, c6 = st.columns(2)
with c5:
    roll_vol_df = pd.DataFrame(
        {
            col: rolling_volatility(simple_returns(filtered[col].dropna()), window=6) * 100.0
            for col in filtered.columns
        }
    ).dropna(how="all")
    if not roll_vol_df.empty:
        st.plotly_chart(
            line_chart(roll_vol_df, "5. 6-Month Rolling Annualized Volatility (%)", "Volatility (%)", ".2f"),
            use_container_width=True,
        )
    else:
        st.info("Need at least 7 monthly observations for 6-month rolling volatility.")
with c6:
    dd_df = pd.DataFrame(
        {col: drawdown_series(filtered[col].dropna()) for col in filtered.columns}
    )
    st.plotly_chart(drawdown_chart(dd_df, "6. Historical Drawdown (%)"), use_container_width=True)

# Chart 7: Correlation Heatmap & Data-Driven Observations
c7, c8 = st.columns([1.1, 1.2])
with c7:
    corr = correlation_matrix(filtered)
    if not corr.empty:
        st.plotly_chart(
            correlation_heatmap(corr, "7. Overlapping Monthly Return Correlation"),
            use_container_width=True,
        )
    else:
        st.info("Insufficient overlapping observations to compute correlation matrix.")

with c8:
    st.subheader("Data-Driven Observations")
    obs_rows = []
    for col in filtered.columns:
        s_col = filtered[col].dropna()
        if len(s_col) >= 2:
            st_c = summarize_asset(s_col, frequency="monthly")
            obs_rows.append(
                {
                    "Asset": col,
                    "Window": f"{s_col.index[0].strftime('%Y-%m')} to {s_col.index[-1].strftime('%Y-%m')}",
                    "Total Return (%)": round((st_c["total_return"] or 0) * 100, 2),
                    "Ann. Volatility (%)": round((st_c["annualized_volatility"] or 0) * 100, 2),
                    "Max Drawdown (%)": round((st_c["max_drawdown"] or 0) * 100, 2),
                }
            )
    if obs_rows:
        obs_df = pd.DataFrame(obs_rows)
        st.dataframe(obs_df, use_container_width=True, hide_index=True)
        best_ret = obs_df.loc[obs_df["Total Return (%)"].idxmax()]
        worst_dd = obs_df.loc[obs_df["Max Drawdown (%)"].idxmin()]
        low_vol = obs_df.loc[obs_df["Ann. Volatility (%)"].idxmin()]
        st.markdown(
            f"- **Highest cumulative return:** {best_ret['Asset']} (+{best_ret['Total Return (%)']:.2f}% over {best_ret['Window']}).\n"
            f"- **Greatest drawdown:** {worst_dd['Asset']} ({worst_dd['Max Drawdown (%)']:.2f}% over {worst_dd['Window']}).\n"
            f"- **Least volatile:** {low_vol['Asset']} ({low_vol['Ann. Volatility (%)']:.2f}% annualized over {low_vol['Window']}).\n"
            "- *Note: Historical performance does not predict future returns.*"
        )

render_footer_disclaimer()
