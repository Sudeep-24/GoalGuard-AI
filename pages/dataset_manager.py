"""Page 12: Dataset Manager."""

from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from src.data_loader import PROCESSED_DIR, TEMPLATES_DIR, import_real_datasets
from src.data_validation import SUPPORTED_UNITS, validate_uploaded_price_df
from src.ui_helpers import (
    get_db,
    render_footer_disclaimer,
    render_page_header,
    render_sidebar_status,
)

is_demo = render_sidebar_status()
render_page_header(
    "Dataset Manager",
    "Inspect active datasets, data quality warnings, import history, CSV templates, and upload custom CSV/Excel files.",
    is_demo,
)

db, _ = get_db()

st.subheader("1. Registered Dataset Sources")
sources_df = db.get_dataset_sources()
if not sources_df.empty:
    disp = sources_df[
        ["dataset_key", "dataset_name", "source_name", "frequency", "unit", "date_start", "date_end", "observation_count", "last_imported_at"]
    ]
    st.dataframe(disp, use_container_width=True, hide_index=True)

    with st.expander("Data Quality Warnings & Cleaning Summary"):
        for _, row in sources_df.iterrows():
            qs = json.loads(row["quality_summary_json"] or "{}")
            st.markdown(f"**{row['dataset_name']}** (`{row['file_name']}`)")
            st.write(
                f"Original rows: {qs.get('original_row_count')} | Cleaned rows: {qs.get('cleaned_row_count')} | "
                f"Duplicates removed: {qs.get('duplicate_count')} | Missing values: {qs.get('missing_values')}"
            )
            for w in qs.get("warnings", []):
                st.warning(w)

q_csv = PROCESSED_DIR / "data_quality_report.csv"
c_btn1, c_btn2 = st.columns(2)
with c_btn1:
    if st.button("Re-run Real Dataset Import Pipeline"):
        with st.spinner("Re-importing datasets from data/real/..."):
            import_real_datasets(db)
            st.cache_data.clear()
        st.success("Re-imported real datasets into SQLite and data/processed/.")
        st.rerun()
with c_btn2:
    if q_csv.exists():
        st.download_button(
            "Download Data Quality Report (CSV)",
            data=q_csv.read_bytes(),
            file_name="data_quality_report.csv",
            mime="text/csv",
        )

st.subheader("2. Upload & Validate Custom Asset Price CSV / Excel")
uploaded = st.file_uploader("Upload CSV or Excel (.xlsx/.xls)", type=["csv", "xlsx", "xls"])
if uploaded is not None:
    if uploaded.name.lower().endswith(".csv"):
        raw_up = pd.read_csv(uploaded)
    else:
        raw_up = pd.read_excel(uploaded)

    st.write(f"Preview of `{uploaded.name}` ({len(raw_up)} rows):")
    st.dataframe(raw_up.head(10), use_container_width=True, hide_index=True)

    cols = list(raw_up.columns)
    m1, m2, m3, m4 = st.columns(4)
    asset_code = m1.text_input("Asset Code (e.g. CUSTOM_EQ)", value="CUSTOM_ASSET").strip().upper()
    date_col = m2.selectbox("Date Column", options=cols, index=0)
    price_col = m3.selectbox("Price Column", options=cols, index=min(1, len(cols) - 1))
    unit_val = m4.selectbox("Unit", options=sorted(SUPPORTED_UNITS))
    src_attr = st.text_input("Source Attribution", value=f"User Upload ({uploaded.name})")

    if st.button("Validate & Import Uploaded Dataset", type="primary"):
        cleaned_up, rep = validate_uploaded_price_df(raw_up, date_col, price_col, unit_val)
        if cleaned_up.empty:
            st.error("No valid rows remained after cleaning.")
        else:
            db.upsert_asset(
                asset_code=asset_code,
                asset_name=asset_code,
                category="Custom",
                unit=unit_val,
                frequency="monthly",
                price_basis="uploaded",
                is_total_return=False,
                is_demo=False,
                source_name=src_attr,
            )
            cnt = db.replace_price_history(
                asset_code, cleaned_up, "monthly", "uploaded", unit_val, False, src_attr
            )
            db.log_import(
                asset_code,
                uploaded.name,
                src_attr,
                rep["original_row_count"],
                rep["cleaned_row_count"],
                rep["duplicate_count"],
                rep["missing_values"],
                rep["invalid_dates"] + rep["invalid_prices"],
                "SUCCESS",
                rep["warnings"],
            )
            cleaned_up.to_csv(PROCESSED_DIR / f"{asset_code.lower()}_cleaned.csv", index=False)
            st.cache_data.clear()
            st.success(f"Imported {cnt} cleaned rows for {asset_code}. Quality report: {rep['cleaned_row_count']}/{rep['original_row_count']} rows kept.")

st.subheader("3. Downloadable CSV Templates")
t_cols = st.columns(3)
for idx, fname in enumerate(["asset_price_template.csv", "inflation_template.csv", "fd_rates_template.csv"]):
    fpath = TEMPLATES_DIR / fname
    if fpath.exists():
        t_cols[idx].download_button(
            label=f"Download {fname}",
            data=fpath.read_bytes(),
            file_name=fname,
            mime="text/csv",
        )

st.subheader("4. Import History")
hist_df = db.get_import_history(limit=25)
if not hist_df.empty:
    st.dataframe(
        hist_df[["dataset_key", "file_name", "source_name", "original_rows", "cleaned_rows", "duplicates_removed", "status", "imported_at"]],
        use_container_width=True,
        hide_index=True,
    )

render_footer_disclaimer()
