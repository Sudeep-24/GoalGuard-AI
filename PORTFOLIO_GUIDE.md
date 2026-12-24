# GoalGuard AI — GitHub, LinkedIn & Resume Portfolio Guide

## Project Summary
**GoalGuard AI** is a full-stack Python & Streamlit financial goal and investment analytics platform that ingests real historical Indian datasets (RBI Gold & Silver, NSE Nifty 50, World Bank CPI Inflation, and SBI Term Deposit rates) into SQLite, performs statistical risk/return analysis, runs 5,000-path block-bootstrap Monte Carlo simulations, and generates downloadable PDF research reports.

## Problem Solved
Retail investors and analysts often rely on oversimplified static return calculators that ignore inflation erosion, cross-asset correlations, sequence-of-returns risk, and data-basis differences (e.g., Price Index vs. Total Return Index, monthly average vs. month-end prices). GoalGuard AI bridges this gap with a transparent, reproducible, local-first analytics engine.

## Core Skills Demonstrated
- **Financial & Quantitative Analytics:** CAGR, annualized volatility, maximum drawdown, Time-Weighted Return (TWR), Fisher real returns, aligned monthly block-bootstrap Monte Carlo simulation.
- **Data Engineering & SQL:** Multi-format ETL (`pdfplumber`, `openpyxl`, `zipfile`, `pandas`), automated data quality reporting, parameterized SQLite persistence.
- **Full-Stack Python & Visualization:** 12-page modular Streamlit application, interactive Plotly fan/drawdown/correlation charts, ReportLab PDF report generation, deterministic Pytest suite.

## 60-Second Demo Script
1. **0:00–0:15 (Overview):** Show the `"Real historical data"` badge and explain the 4 real datasets (RBI, NSE, World Bank, SBI) stored in SQLite.
2. **0:15–0:30 (Goal & Portfolio):** Enter the ₹20L House Purchase goal in Financial Goal Planner, then compare a Growth vs. Balanced portfolio in Portfolio Simulator.
3. **0:30–0:45 (Monte Carlo):** Run 5,000 block-bootstrap paths and highlight the 10th/50th/90th percentile wealth fan chart and goal attainment estimate.
4. **0:45–1:00 (Assistant & PDF):** Ask the Research Assistant *"How did gold compare with Nifty 50?"* and download the generated PDF research report.

## LinkedIn Post Draft
> Excited to share **GoalGuard AI** — an open-source Financial Goal & Investment Analytics Platform built with Python, Streamlit, Plotly, SQLite, and SciPy.
>
> Instead of relying on hardcoded assumptions, I built an end-to-end ETL pipeline for real Indian financial datasets (RBI Gold & Silver monthly averages, NSE Nifty 50 daily/month-end price index, World Bank annual CPI inflation, and SBI retail FD rate schedules) with automated data-quality reporting.
>
> Key modules include:
> - Multi-asset risk/return & drawdown analytics
> - Inflation-adjusted Financial Goal Planner
> - 5,000-path aligned historical block-bootstrap Monte Carlo simulator
> - Look-ahead-free Historical Backtester
> - Deterministic AI Research Assistant & ReportLab PDF generator
>
> *Built strictly for educational research and simulation.*

## Three Resume Bullet Points
- Built **GoalGuard AI**, a 12-page Python/Streamlit financial analytics platform integrating RBI, NSE, World Bank, and SBI datasets into SQLite with automated validation and data-quality reporting.
- Implemented a reproducible 5,000-path aligned historical block-bootstrap Monte Carlo engine and look-ahead-free portfolio backtester in NumPy/Pandas/SciPy to evaluate goal attainment and sequence-of-returns risk.
- Engineered a deterministic local Research Assistant, interactive Plotly dashboards, ReportLab PDF export pipeline, and a Pytest verification suite covering financial math, ETL edge cases, and simulation reproducibility.

## Interview Questions & Answers
1. **Why use block bootstrap instead of normal-distribution Monte Carlo?**
   *Block bootstrap samples contiguous historical monthly return blocks across all assets simultaneously, preserving cross-asset correlations and fat-tailed empirical behavior without assuming normality.*
2. **Why separate Price Index vs. Total Return Index and monthly average vs. month-end prices?**
   *A Price Index excludes reinvested dividends and understates equity total return, while monthly averaging smooths intra-month volatility and drawdowns. Documenting these prevents misleading comparisons.*
3. **How do you prevent look-ahead bias in backtesting?**
   *The backtester strictly slices historical price data to `[start_date, end_date]` before computing returns, rebalancing, or drawdowns.*
