# GoalGuard AI — Data Sources & Cleaning Documentation

This document records the original real datasets staged in `data/real/`, their cleaned counterparts in `data/processed/`, and all methodological limitations.

## 1. Gold & Silver Domestic Prices (`rbi_gold_silver_table164.pdf`)
- **Original Source:** Reserve Bank of India (RBI) — *Table 164: Monthly Average Price of Gold and Silver in Domestic and Foreign Markets* (underlying Mumbai prices sourced from Business Standard / Business Line / The Economic Times / IBJA).
- **Frequency:** Monthly (`monthly_average` price basis).
- **Units:**
  - `GOLD` (Mumbai): `INR per 10 grams`
  - `SILVER` (Mumbai): `INR per kilogram`
- **Historical Coverage:** April 2022 (`2022-23 Apr`) through April 2026 (`2026-27 Apr`) — **49 monthly observations**.
- **Cleaning Steps:**
  - Extracted via `pdfplumber`, mapped Indian financial year (`YYYY-YY`) + month names to calendar month-end dates (`2022-04-30` to `2026-04-30`), skipped `Average` summary rows, separated into `GOLD` and `SILVER` asset series, and saved to `data/processed/gold_silver_cleaned.csv`.
- **Limitations:** Prices represent **monthly averages**, not month-end closing prices. Monthly averaging smooths intra-month volatility and may understate peak-to-trough drawdowns compared to daily/month-end series.

## 2. Nifty 50 Equity Index (`nifty50_index.csv`)
- **Original Source:** NSE Indices (`NIFTY 50` historical daily OHLC CSV).
- **Frequency:** Daily trading observations (`248` rows), resampled to monthly (`13` months) using the **last available trading observation within each calendar month**.
- **Unit & Basis:** `Index points (Price Index)` — **dividends excluded** (`is_total_return = False`).
- **Historical Coverage:** `2025-12-22` to `2026-12-22`.
- **Cleaning Steps:** Parsed dates, stripped numeric formatting, sorted chronologically, deduplicated by date, saved daily cleaned data to `data/processed/nifty50_daily_cleaned.csv` and month-end resampled series to `data/processed/nifty50_monthly_cleaned.csv`.
- **Limitations:**
  1. Contains **Price Index** values only (excludes reinvested dividends, unlike a Total Return Index).
  2. Overlapping monthly coverage with RBI Gold/Silver spans **December 2025 to April 2026 (5 months)**. Multi-asset comparisons and block-bootstrap simulations explicitly warn about this short overlap.

## 3. India Consumer Price Inflation (`india_inflation_worldbank.zip`)
- **Original Source:** World Bank Open Data (`API_FP.CPI.TOTL.ZG_DS2_en_csv_v2_9321.csv`), Indicator `FP.CPI.TOTL.ZG` (*Inflation, consumer prices (annual %)*).
- **Frequency:** Annual (preserved).
- **Historical Coverage:** `1960` to `2025` (**66 annual observations**).
- **Cleaning Steps:** Extracted from ZIP, skipped 4 World Bank metadata header rows, filtered `Country Name == 'India'`, unpivoted year columns, dropped nulls, saved to `data/processed/india_inflation_cleaned.csv`.
- **Limitations:** Annual CPI figures are not represented as measured monthly inflation. Where monthly inflation assumptions are needed in simulations, an explicit geometric conversion `(1 + r_annual)^(1/12) - 1` is documented.

## 4. Fixed Deposit Rates (`sbi_fd_rates_20261215.pdf`)
- **Original Source:** State Bank of India (SBI) — *Revision in Interest Rates on Retail Domestic Term Deposits (Below Rs. 3 crore) w.e.f. 15.12.2026* (plus Non-Callable deposits and Amrit Vrishti / Sapta Nidhi-777 schemes).
- **Frequency:** Dated offer (`effective_date = 2026-12-15`).
- **Customer Categories:** `General Public` and `Senior Citizen` (including 50 bps *SBI We-care* premium on 5–10 year deposits).
- **Limitations:** Treated strictly as dated offers. Historical FD rate time-series are not included; therefore, historical portfolio backtests and Monte Carlo simulations use an **explicitly labeled editable FD rate assumption** (default 6.50% p.a.).

## 5. Synthetic Demo Fallback (`data/demo/`)
- Generated deterministically (`seed = 42`) by `scripts/generate_demo_data.py` solely as a visibly labeled fallback (`"Simulated demo data"`). Never mixed with or presented as real historical market data.
