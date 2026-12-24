"""Page 8: Fixed Deposit Calculator."""

from __future__ import annotations

import streamlit as st

from src.fd_calculator import COMPOUNDING_FREQ, calculate_fd_maturity, compare_fd_tenures
from src.ui_helpers import (
    load_fd_rates,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Fixed Deposit Calculator",
    "Compute FD maturity, interest earned, inflation-adjusted value, and inspect dated bank rate schedules.",
    is_demo,
)

fd_df = load_fd_rates(is_demo=is_demo)

c1, c2, c3, c4, c5, c6 = st.columns(6)
principal = c1.number_input("Principal (₹)", min_value=1_000.0, value=500_000.0, step=25_000.0)
rate_pct = c2.number_input("Annual Rate (% p.a.)", min_value=0.0, max_value=20.0, value=float(st.session_state["fd_rate_pct"]), step=0.05)
tenure_yrs = c3.number_input("Tenure (Years)", min_value=0.25, max_value=20.0, value=3.0, step=0.25)
comp_freq = c4.selectbox("Compounding", options=list(COMPOUNDING_FREQ.keys()), index=1)
inf_pct = c5.number_input("Inflation (% p.a.)", min_value=0.0, max_value=25.0, value=float(st.session_state["inflation_pct"]), step=0.25)
tax_slab = c6.number_input("Tax Slab (%)", min_value=0.0, max_value=42.0, value=0.0, step=5.0)

res = calculate_fd_maturity(principal, rate_pct, tenure_yrs, comp_freq, inf_pct, tax_slab_pct=tax_slab)

k1, k2, k3 = st.columns(3)
k1.metric("Pre-Tax Maturity", f"₹{res.maturity_amount:,.0f}")
k2.metric("Total Interest Earned", f"₹{res.interest_earned:,.0f}")
k3.metric("Effective Annual Yield", f"{res.effective_annual_yield_pct:.2f}%")

k4, k5, k6 = st.columns(3)
k4.metric("Post-Tax Maturity", f"₹{res.post_tax_maturity:,.0f}", delta=f"-₹{res.tax_on_interest:,.0f} tax" if res.tax_on_interest > 0 else None, delta_color="inverse")
k5.metric("Pre-Tax Real Value", f"₹{res.real_maturity_value:,.0f}")
k6.metric("Post-Tax Real Value", f"₹{res.post_tax_real_value:,.0f}")

st.subheader("Provided Bank Fixed Deposit Rate Schedule (Dated Offers)")
if not fd_df.empty:
    cats = fd_df["customer_category"].unique().tolist()
    sel_cat = st.radio("Customer Category", options=cats, horizontal=True)
    sub = fd_df[fd_df["customer_category"] == sel_cat]
    st.dataframe(
        sub[["bank_name", "scheme_name", "effective_date", "tenure_label", "annual_rate_pct", "deposit_tier", "notes"]],
        use_container_width=True,
        hide_index=True,
    )

    st.subheader(f"Tenure Comparison for ₹{principal:,.0f} ({sel_cat})")
    cmp_df = compare_fd_tenures(principal, fd_df, customer_category=sel_cat, compounding_frequency=comp_freq, inflation_pct=inf_pct)
    if not cmp_df.empty:
        st.dataframe(cmp_df, use_container_width=True, hide_index=True)
else:
    st.info("No FD rate schedule found in the database.")

st.caption(
    "Note: Bank FD rates shown are dated offers as of their stated effective date and are not guaranteed to be "
    "currently available or historically applicable. Actual bank maturity payouts may vary based on TDS, premature withdrawal, and product terms."
)
render_footer_disclaimer()
