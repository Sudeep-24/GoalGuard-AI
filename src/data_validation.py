"""Dataset validation and data quality reporting utilities."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd

SUPPORTED_UNITS = {
    "INR per 10 grams",
    "INR per kilogram",
    "Index points (Price Index)",
    "Index points (TRI)",
    "Percent (% p.a.)",
}


def validate_required_columns(
    df: pd.DataFrame, required_cols: list[str]
) -> tuple[bool, list[str]]:
    """Check that all required columns exist in the DataFrame."""
    missing = [col for col in required_cols if col not in df.columns]
    return len(missing) == 0, missing


def clean_numeric_series(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse numeric values, stripping commas/currency symbols, and count invalid entries."""
    raw = series.astype(str).str.strip()
    cleaned_str = (
        raw.str.replace(",", "", regex=False)
        .str.replace("₹", "", regex=False)
        .str.replace("%", "", regex=False)
        .str.replace("*", "", regex=False)
        .str.strip()
    )
    cleaned_str = cleaned_str.replace({"": None, "nan": None, "None": None, "NA": None, "-": None})
    numeric = pd.to_numeric(cleaned_str, errors="coerce")
    invalid_count = int((cleaned_str.notna() & numeric.isna()).sum())
    return numeric, invalid_count


def parse_dates_column(series: pd.Series) -> tuple[pd.Series, int]:
    """Parse a date column flexibly and count invalid non-null entries."""
    raw = series.astype(str).str.strip()
    non_empty = raw.replace({"": None, "nan": None, "None": None, "NaT": None})
    parsed = pd.to_datetime(non_empty, errors="coerce", format="mixed")
    invalid_count = int((non_empty.notna() & parsed.isna()).sum())
    return parsed, invalid_count


def find_missing_months(dates: pd.Series) -> list[str]:
    """Identify missing calendar months between the first and last date."""
    clean = pd.to_datetime(dates, errors="coerce").dropna()
    if len(clean) < 2:
        return []
    periods = clean.dt.to_period("M")
    full_range = pd.period_range(periods.min(), periods.max(), freq="M")
    missing = sorted(set(full_range) - set(periods))
    return [str(p) for p in missing]


def build_quality_report(
    dataset_key: str,
    original_rows: int,
    cleaned_rows: int,
    duplicates_removed: int,
    missing_values: int,
    invalid_dates: int,
    invalid_prices: int,
    unrecognized_units: list[str] | None = None,
    dates: pd.Series | None = None,
    warnings: list[str] | None = None,
    check_monthly_gaps: bool = True,
) -> dict[str, Any]:
    """Build a structured data quality summary dictionary."""
    date_start = None
    date_end = None
    missing_months: list[str] = []
    if dates is not None and not dates.empty:
        valid_dates = pd.to_datetime(dates, errors="coerce").dropna()
        if not valid_dates.empty:
            date_start = valid_dates.min().strftime("%Y-%m-%d")
            date_end = valid_dates.max().strftime("%Y-%m-%d")
            if check_monthly_gaps:
                missing_months = find_missing_months(valid_dates)

    return {
        "dataset_key": dataset_key,
        "original_row_count": int(original_rows),
        "cleaned_row_count": int(cleaned_rows),
        "duplicate_count": int(duplicates_removed),
        "missing_values": int(missing_values),
        "invalid_dates": int(invalid_dates),
        "invalid_prices": int(invalid_prices),
        "unrecognized_units": unrecognized_units or [],
        "date_start": date_start,
        "date_end": date_end,
        "missing_months_count": len(missing_months),
        "missing_months": missing_months[:24],
        "warnings": warnings or [],
    }


def save_quality_report(reports: list[dict[str, Any]], output_dir: Path) -> Path:
    """Save aggregated data quality report to JSON and CSV in processed directory."""
    output_dir.mkdir(parents=True, exist_ok=True)
    json_path = output_dir / "data_quality_report.json"
    csv_path = output_dir / "data_quality_report.csv"
    json_path.write_text(json.dumps(reports, indent=2), encoding="utf-8")

    flat_rows = []
    for rep in reports:
        flat_rows.append(
            {
                "dataset_key": rep.get("dataset_key"),
                "original_row_count": rep.get("original_row_count"),
                "cleaned_row_count": rep.get("cleaned_row_count"),
                "duplicate_count": rep.get("duplicate_count"),
                "missing_values": rep.get("missing_values"),
                "invalid_dates": rep.get("invalid_dates"),
                "invalid_prices": rep.get("invalid_prices"),
                "date_start": rep.get("date_start"),
                "date_end": rep.get("date_end"),
                "missing_months_count": rep.get("missing_months_count"),
                "warnings": " | ".join(rep.get("warnings", [])),
            }
        )
    pd.DataFrame(flat_rows).to_csv(csv_path, index=False)
    return csv_path


def validate_uploaded_price_df(
    df: pd.DataFrame,
    date_col: str,
    price_col: str,
    unit: str,
) -> tuple[pd.DataFrame, dict[str, Any]]:
    """Validate and clean a user-uploaded CSV/Excel price dataset."""
    original_rows = len(df)
    warnings: list[str] = []
    unrecognized_units = [] if unit in SUPPORTED_UNITS else [unit]
    if unrecognized_units:
        warnings.append(f"Unrecognized unit '{unit}'. Verify consistency before comparing.")

    working = pd.DataFrame()
    parsed_dates, invalid_dates = parse_dates_column(df[date_col])
    parsed_prices, invalid_prices = clean_numeric_series(df[price_col])

    working["date"] = parsed_dates
    working["price"] = parsed_prices

    missing_values = int(working.isna().sum().sum())
    working = working.dropna(subset=["date", "price"])
    non_positive = int((working["price"] <= 0).sum())
    if non_positive > 0:
        warnings.append(f"Removed {non_positive} non-positive price rows.")
        working = working[working["price"] > 0]

    before_dedup = len(working)
    working = working.sort_values("date").drop_duplicates(subset=["date"], keep="last")
    duplicates_removed = before_dedup - len(working)

    if invalid_dates > 0:
        warnings.append(f"{invalid_dates} rows had invalid dates and were excluded.")
    if invalid_prices > 0:
        warnings.append(f"{invalid_prices} rows had invalid numeric prices and were excluded.")
    if duplicates_removed > 0:
        warnings.append(f"Removed {duplicates_removed} duplicate date rows (kept last).")

    report = build_quality_report(
        dataset_key="custom_upload",
        original_rows=original_rows,
        cleaned_rows=len(working),
        duplicates_removed=duplicates_removed,
        missing_values=missing_values,
        invalid_dates=invalid_dates,
        invalid_prices=invalid_prices + non_positive,
        unrecognized_units=unrecognized_units,
        dates=working["date"],
        warnings=warnings,
    )
    return working.reset_index(drop=True), report
