# GoalGuard AI — Financial Goal & Investment Analytics Platform
## Live Website

[🚀 Launch GoalGuard AI] (https://goalguard-ai.streamlit.app/)


GoalGuard AI is a local-first, open-source Python and Streamlit financial analytics platform designed to analyze real historical Indian market datasets (RBI Gold & Silver, NSE Nifty 50, World Bank India CPI Inflation, and SBI Retail Fixed Deposit rates), model financial goals, backtest portfolios, and run reproducible Monte Carlo block-bootstrap simulations.

> **Educational Disclaimer:** GoalGuard AI is an educational research and simulation tool. It does not provide licensed financial advice, personalized buy/sell recommendations, or guaranteed investment returns.

---

## Key Features

- **12 Interactive Analytical Pages:** Overview Dashboard, Asset Analytics, Financial Goal Planner, Portfolio Simulator, Monte Carlo Simulation, Historical Backtesting, Inflation Analysis, Fixed Deposit Calculator, AI Research Assistant, Scenario Comparison, Reports, and Dataset Manager.
- **Real Data First Pipeline:** Automated ingestion and cleaning of PDF, CSV, and ZIP datasets into SQLite and `data/processed/`, with automated data quality reports and a visible `"Real historical data"` vs `"Simulated demo data"` status indicator.
- **Reproducible Monte Carlo Engine:** 5,000-path aligned historical monthly return block-bootstrap simulation preserving cross-asset correlations, with percentile fan charts, goal attainment estimates, and shortfall analytics.
- **GoalGuard Research Assistant:** Deterministic local intent parser backed directly by SQLite queries and analytics functions (with optional local Ollama integration).
- **Downloadable PDF & CSV Reports:** ReportLab PDF research report generation alongside CSV exports for historical prices, scenarios, and simulation percentiles.

## Technology Stack

- **Language:** Python 3.11+ (tested on Python 3.13)
- **Frontend:** Streamlit, Plotly
- **Data & Math:** Pandas, NumPy, SciPy
- **Database:** SQLite (`sqlite3` with parameterized SQL)
- **Parsing & Reporting:** `pdfplumber`, `openpyxl`, `reportlab`
- **Testing:** Pytest

## Architecture

```
data/real/ (PDF, CSV, ZIP)
   │
   ▼
src/data_cleaning.py + src/data_validation.py
   ├──► data/processed/ (Cleaned CSVs + Data Quality Report)
   └──► data/goalguard.db (SQLite: assets, price_history, inflation_history, fd_rates, scenarios)
           │
           ▼
src/ (metrics, goal_calculator, portfolio, simulation, backtesting, inflation, fd_calculator, assistant)
           │
           ├──► pages/ (12 Streamlit Pages + Plotly Charts)
           └──► src/report_generator.py (ReportLab PDF + CSV Exports)
```

## Windows Installation & Running (PowerShell)

### Option A: Using `python` directly (when `py` launcher is unavailable)
```powershell
cd C:\Users\sudee\.gemini\antigravity\scratch\GoalGuard-AI
python -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts\import_data.py
python -m streamlit run app.py
```

### Option B: Using the `py` launcher (if installed)
```powershell
py -3.11 -m venv .venv
.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python scripts\import_data.py
python -m streamlit run app.py
```

### Running Tests
```powershell
python -m pytest -v
```

## Guided Demo Workflow

1. **Overview Dashboard:** Inspect KPI cards, growth of ₹1,00,000, rolling volatility, drawdowns, and correlations.
2. **Asset Analytics:** Compare Gold, Silver, and Nifty 50 on aligned dates and review metric definitions.
3. **Financial Goal Planner:** Enter a goal (e.g., *House Purchase*, ₹5,00,000 savings, ₹20,00,000 target, ₹10,000/month, 7 years, 5% inflation).
4. **Portfolio Simulator:** Create two allocations (e.g., 60/20/0/20 vs. 30/30/10/30) and save them to SQLite.
5. **Monte Carlo Simulation:** Run 5,000 aligned block-bootstrap paths with seed `42` and inspect goal attainment frequency.
6. **AI Research Assistant:** Ask *"How did gold compare with Nifty 50?"* or *"How does inflation affect my goal?"*.
7. **Scenario Comparison & Reports:** Compare saved scenarios side by side and download the PDF research report.

## Statistical Methodology & Limitations

- **Monthly Volatility Annualization:** $\sigma_{\text{annual}} = \sigma_{\text{monthly}} \times \sqrt{12}$.
- **Inflation Adjustment:** Future goal target $= \text{Current Target} \times (1 + i)^T$; real returns via Fisher equation $\frac{1 + r_{\text{nom}}}{1 + i} - 1$.
- **Cash-Flow Backtesting:** Separates investment performance (Time-Weighted Return) from contribution cash flows and filters strictly by date range to prevent look-ahead bias.
- **Known Data Limitations:** RBI Gold/Silver prices are monthly averages; Nifty 50 is a Price Index (dividends excluded) with 5 months of overlap (Dec 2025–Apr 2026) against Gold/Silver; World Bank CPI is annual; SBI FD rates are dated offers (`2026-12-15`). See [DATA_SOURCES.md](DATA_SOURCES.md) for full details.
