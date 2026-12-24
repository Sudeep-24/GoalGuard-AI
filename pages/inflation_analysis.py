"""Page 7: Inflation Analysis."""

from __future__ import annotations

import pandas as pd
import streamlit as st

from src.charts import bar_comparison_chart, line_chart
from src.inflation import (
    compute_historical_real_returns,
    future_inflation_adjusted_cost,
    purchasing_power_future,
)
from src.ui_helpers import (
    load_inflation,
    load_wide_prices,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Inflation Analysis",
    "Official annual India CPI inflation trends, purchasing power erosion, and nominal vs. real returns.",
    is_demo,
)

inf_df = load_inflation(is_demo=is_demo)
wide = load_wide_prices(is_demo=is_demo, frequency="monthly")

if inf_df.empty:
    st.warning("No inflation data found.")
    st.stop()

latest_row = inf_df.iloc[-1]
avg_10y = inf_df.tail(10)["inflation_pct"].mean()

k1, k2, k3 = st.columns(3)
k1.metric("Historical Coverage", f"{int(inf_df['year'].min())} – {int(inf_df['year'].max())}")
k2.metric(f"Latest Official Inflation ({int(latest_row['year'])})", f"{latest_row['inflation_pct']:.2f}%")
k3.metric("Trailing 10-Year Mean", f"{avg_10y:.2f}% p.a.")

st.caption("Source: World Bank Consumer Price Index (annual %, FP.CPI.TOTL.ZG). Annual frequency is preserved.")

inf_plot = inf_df.set_index("year")[["inflation_pct"]].rename(columns={"inflation_pct": "Annual CPI Inflation (%)"})
st.plotly_chart(
    line_chart(inf_plot, "Historical Annual India CPI Inflation (%)", "Inflation (%)", ".2f"),
    use_container_width=True,
)

# Purchasing Power & Future Goal Cost Calculator
st.subheader("Purchasing Power & Goal Inflation Calculator")
c1, c2, c3 = st.columns(3)
today_cost = c1.number_input("Amount / Goal in Today's Money (₹)", min_value=1_000.0, value=float(st.session_state["goal_amount"]), step=50_000.0)
assumed_inf = c2.number_input("Assumed Future Inflation (% p.a.)", min_value=0.0, max_value=25.0, value=float(st.session_state["inflation_pct"]), step=0.25)
yrs = c3.number_input("Years", min_value=1, max_value=50, value=int(st.session_state["duration_years"]), step=1)

future_cost = future_inflation_adjusted_cost(today_cost, assumed_inf, int(yrs))
future_pp = purchasing_power_future(today_cost, assumed_inf, int(yrs))

r1, r2 = st.columns(2)
r1.metric(f"Future Goal Cost After {int(yrs)} Years", f"₹{future_cost:,.0f}", delta=f"+₹{future_cost - today_cost:,.0f} inflation impact")
r2.metric(f"Purchasing Power of ₹{today_cost:,.0f} in {int(yrs)} Years", f"₹{future_pp:,.0f}", delta=f"-{((today_cost - future_pp)/today_cost)*100:.1f}% erosion", delta_color="inverse")

# Nominal vs Real Returns
st.subheader("Historical Nominal vs. Real Asset Returns (Calendar Years)")
real_df = compute_historical_real_returns(wide, inf_df)
if not real_df.empty:
    st.dataframe(real_df, use_container_width=True, hide_index=True)
    asset_pick = st.selectbox("Select Asset for Nominal vs. Real Chart", options=real_df["Asset"].unique().tolist())
    sub = real_df[real_df["Asset"] == asset_pick]
    st.plotly_chart(
        bar_comparison_chart(sub, "Year", ["Nominal Return (%)", "Real Return (%)"], f"{asset_pick}: Nominal vs. Inflation-Adjusted Real Return (%)", "Return (%)"),
        use_container_width=True,
    )
else:
    st.info("No overlapping calendar years between asset price history and inflation history.")

render_footer_disclaimer()
