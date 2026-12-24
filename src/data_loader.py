"""Data loading orchestration for real and demo datasets."""

from __future__ import annotations

from pathlib import Path
from typing import Any

import pandas as pd

from scripts.generate_demo_data import generate_demo_datasets
from src.data_cleaning import (
    clean_india_inflation_zip_or_csv,
    clean_nifty50_csv,
    clean_rbi_gold_silver_pdf,
    clean_sbi_fd_rates_pdf,
)
from src.data_validation import save_quality_report
from src.database import DatabaseManager

PROJECT_ROOT = Path(__file__).resolve().parent.parent
REAL_DIR = PROJECT_ROOT / "data" / "real"
PROCESSED_DIR = PROJECT_ROOT / "data" / "processed"
DEMO_DIR = PROJECT_ROOT / "data" / "demo"
TEMPLATES_DIR = PROJECT_ROOT / "data" / "templates"


def ensure_csv_templates(templates_dir: Path | None = None) -> None:
    """Create downloadable CSV templates for Dataset Manager."""
    t_dir = templates_dir or TEMPLATES_DIR
    t_dir.mkdir(parents=True, exist_ok=True)

    pd.DataFrame(
        {
            "Date": ["2025-01-31", "2025-02-28", "2025-03-31"],
            "Price": [80000.0, 82500.0, 84100.0],
        }
    ).to_csv(t_dir / "asset_price_template.csv", index=False)

    pd.DataFrame(
        {
            "Year": [2022, 2023, 2024, 2025],
            "Inflation_Pct": [6.70, 5.65, 4.95, 2.40],
        }
    ).to_csv(t_dir / "inflation_template.csv", index=False)

    pd.DataFrame(
        {
            "Bank": ["Example Bank", "Example Bank"],
            "Effective_Date": ["2026-12-15", "2026-12-15"],
            "Tenure": ["1 Year to 2 Years", "1 Year to 2 Years"],
            "Customer_Category": ["General Public", "Senior Citizen"],
            "Annual_Rate_Pct": [6.50, 7.00],
        }
    ).to_csv(t_dir / "fd_rates_template.csv", index=False)


def import_real_datasets(
    db: DatabaseManager,
    real_dir: Path | None = None,
    processed_dir: Path | None = None,
) -> list[dict[str, Any]]:
    """Clean and import all available real datasets into SQLite and data/processed/."""
    r_dir = real_dir or REAL_DIR
    p_dir = processed_dir or PROCESSED_DIR
    p_dir.mkdir(parents=True, exist_ok=True)
    ensure_csv_templates()

    quality_reports: list[dict[str, Any]] = []

    # 1. RBI Gold & Silver PDF
    rbi_pdf = r_dir / "rbi_gold_silver_table164.pdf"
    if rbi_pdf.exists():
        gold_df, silver_df, rep = clean_rbi_gold_silver_pdf(rbi_pdf, p_dir)
        quality_reports.append(rep)

        src_rbi = "RBI Table 164 (IBJA / Business Standard / ET)"
        db.upsert_asset(
            asset_code="GOLD",
            asset_name="Gold (Mumbai)",
            category="Precious Metal",
            unit="INR per 10 grams",
            frequency="monthly",
            price_basis="monthly_average",
            is_total_return=False,
            is_demo=False,
            source_name=src_rbi,
            notes="Monthly average domestic price in Mumbai.",
        )
        n_gold = db.replace_price_history(
            "GOLD", gold_df, "monthly", "monthly_average", "INR per 10 grams", False, src_rbi
        )
        db.upsert_asset(
            asset_code="SILVER",
            asset_name="Silver (Mumbai)",
            category="Precious Metal",
            unit="INR per kilogram",
            frequency="monthly",
            price_basis="monthly_average",
            is_total_return=False,
            is_demo=False,
            source_name=src_rbi,
            notes="Monthly average domestic price in Mumbai.",
        )
        n_silver = db.replace_price_history(
            "SILVER", silver_df, "monthly", "monthly_average", "INR per kilogram", False, src_rbi
        )
        db.upsert_dataset_source(
            dataset_key="rbi_gold_silver",
            dataset_name="RBI Monthly Average Gold & Silver Prices",
            source_name=src_rbi,
            file_name=rbi_pdf.name,
            frequency="monthly",
            unit="Gold: INR/10g | Silver: INR/kg",
            date_start=rep["date_start"],
            date_end=rep["date_end"],
            observation_count=n_gold + n_silver,
            is_demo=False,
            quality_summary=rep,
        )
        db.log_import(
            "rbi_gold_silver",
            rbi_pdf.name,
            src_rbi,
            rep["original_row_count"],
            rep["cleaned_row_count"],
            rep["duplicate_count"],
            rep["missing_values"],
            rep["invalid_prices"],
            "SUCCESS",
            rep["warnings"],
        )

    # 2. Nifty 50 Price Index CSV
    nifty_csv = r_dir / "nifty50_index.csv"
    if nifty_csv.exists():
        daily_df, monthly_df, rep = clean_nifty50_csv(nifty_csv, p_dir)
        quality_reports.append(rep)

        src_nifty = "NSE Indices (Price Index - Dividends Excluded)"
        db.upsert_asset(
            asset_code="NIFTY50",
            asset_name="Nifty 50 (Price Index)",
            category="Equity Index",
            unit="Index points (Price Index)",
            frequency="monthly",
            price_basis="month_end_close",
            is_total_return=False,
            is_demo=False,
            source_name=src_nifty,
            notes="Price index only (excludes reinvested dividends). Monthly series uses last trading day of each month.",
        )
        db.replace_price_history(
            "NIFTY50",
            daily_df,
            "daily",
            "daily_close",
            "Index points (Price Index)",
            False,
            src_nifty,
        )
        n_nifty_m = db.replace_price_history(
            "NIFTY50",
            monthly_df,
            "monthly",
            "month_end_close",
            "Index points (Price Index)",
            False,
            src_nifty,
        )
        db.upsert_dataset_source(
            dataset_key="nifty50_price_index",
            dataset_name="Nifty 50 Historical Price Index",
            source_name=src_nifty,
            file_name=nifty_csv.name,
            frequency="daily -> monthly (last trading day)",
            unit="Index points (Price Index)",
            date_start=rep["date_start"],
            date_end=rep["date_end"],
            observation_count=len(daily_df),
            is_demo=False,
            quality_summary=rep,
        )
        db.log_import(
            "nifty50_price_index",
            nifty_csv.name,
            src_nifty,
            rep["original_row_count"],
            rep["cleaned_row_count"],
            rep["duplicate_count"],
            rep["missing_values"],
            rep["invalid_dates"] + rep["invalid_prices"],
            "SUCCESS",
            rep["warnings"],
        )

    # 3. World Bank India Inflation
    inf_zip = r_dir / "india_inflation_worldbank.zip"
    if inf_zip.exists():
        inf_df, rep = clean_india_inflation_zip_or_csv(inf_zip, p_dir)
        quality_reports.append(rep)

        src_wb = "World Bank (FP.CPI.TOTL.ZG)"
        n_inf = db.replace_inflation_history(inf_df, is_demo=False, source_name=src_wb)
        db.upsert_dataset_source(
            dataset_key="india_inflation",
            dataset_name="India Annual CPI Inflation",
            source_name=src_wb,
            file_name=inf_zip.name,
            frequency="annual",
            unit="Percent (% p.a.)",
            date_start=str(int(inf_df["year"].min())),
            date_end=str(int(inf_df["year"].max())),
            observation_count=n_inf,
            is_demo=False,
            quality_summary=rep,
        )
        db.log_import(
            "india_inflation",
            inf_zip.name,
            src_wb,
            rep["original_row_count"],
            rep["cleaned_row_count"],
            rep["duplicate_count"],
            rep["missing_values"],
            0,
            "SUCCESS",
            rep["warnings"],
        )

    # 4. SBI FD Rates PDF
    fd_pdf = r_dir / "sbi_fd_rates_20261215.pdf"
    if fd_pdf.exists():
        fd_df, rep = clean_sbi_fd_rates_pdf(fd_pdf, p_dir)
        quality_reports.append(rep)

        src_sbi = "State Bank of India (w.e.f. 15.12.2026)"
        n_fd = db.replace_fd_rates(fd_df, is_demo=False, source_name=src_sbi)
        db.upsert_dataset_source(
            dataset_key="sbi_fd_rates",
            dataset_name="SBI Retail Domestic Term Deposit Rates",
            source_name=src_sbi,
            file_name=fd_pdf.name,
            frequency="dated_offer",
            unit="Percent (% p.a.)",
            date_start=rep["date_start"],
            date_end=rep["date_end"],
            observation_count=n_fd,
            is_demo=False,
            quality_summary=rep,
        )
        db.log_import(
            "sbi_fd_rates",
            fd_pdf.name,
            src_sbi,
            rep["original_row_count"],
            rep["cleaned_row_count"],
            0,
            0,
            0,
            "SUCCESS",
            rep["warnings"],
        )

    if quality_reports:
        save_quality_report(quality_reports, p_dir)

    return quality_reports


def import_demo_datasets(db: DatabaseManager) -> None:
    """Import reproducible synthetic demo datasets as fallback."""
    demo = generate_demo_datasets(DEMO_DIR)
    prices_df = demo["prices"]
    src_demo = "Simulated Demo Data (Seed 42)"

    meta = {
        "NIFTY50": ("Nifty 50 (Demo)", "Equity Index", "Index points (Demo)"),
        "GOLD": ("Gold (Demo)", "Precious Metal", "INR per 10 grams (Demo)"),
        "SILVER": ("Silver (Demo)", "Precious Metal", "INR per kilogram (Demo)"),
    }
    for code, (name, cat, unit) in meta.items():
        # Never overwrite real asset metadata with demo metadata.
        real_assets = db.get_assets(is_demo=False)
        if not real_assets.empty and code in set(real_assets["asset_code"]):
            continue
        db.upsert_asset(
            asset_code=code,
            asset_name=name,
            category=cat,
            unit=unit,
            frequency="monthly",
            price_basis="simulated_demo",
            is_total_return=False,
            is_demo=True,
            source_name=src_demo,
            notes="Synthetic fallback data.",
        )
        sub = prices_df[["date", code]].rename(columns={code: "price"})
        db.replace_price_history(code, sub, "monthly", "simulated_demo", unit, True, src_demo)

    db.replace_inflation_history(demo["inflation"], is_demo=True, source_name=src_demo)
    db.replace_fd_rates(demo["fd_rates"], is_demo=True, source_name=src_demo)


def ensure_database_initialized(db: DatabaseManager | None = None) -> tuple[DatabaseManager, bool]:
    """Initialize DB with real data first, or demo fallback if no real data exists."""
    manager = db or DatabaseManager()
    if not manager.has_real_data():
        reports = import_real_datasets(manager)
        if not reports and not manager.has_demo_data():
            import_demo_datasets(manager)
    if not manager.has_demo_data():
        import_demo_datasets(manager)
    return manager, manager.has_real_data()
