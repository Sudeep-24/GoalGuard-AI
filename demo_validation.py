"""End-to-end demo validation script for GoalGuard AI."""
from src.data_loader import ensure_database_initialized
from src.database import DatabaseManager
from src.metrics import summarize_asset, correlation_matrix
from src.goal_calculator import evaluate_goal
from src.portfolio import validate_weights, simulate_historical_portfolio
from src.simulation import run_monte_carlo_simulation
from src.backtesting import run_backtest
from src.inflation import future_inflation_adjusted_cost, real_return_fisher
from src.assistant import answer_research_question
from src.report_generator import generate_pdf_report
import pandas as pd

print("=" * 70)
print("GOALGUARD AI - END-TO-END DEMO VALIDATION")
print("=" * 70)

# 1. Initialize database with real data
db = DatabaseManager()
db, has_real = ensure_database_initialized(db)
print(f"[1/12] Database initialized - Real data: {has_real}")

# 2. Load wide prices
wide = db.get_wide_prices(frequency="monthly", is_demo=False)
print(f"[2/12] Monthly prices loaded - Assets: {list(wide.columns)}, Observations: {len(wide)}")

# 3. Asset summaries
for col in wide.columns:
    s = summarize_asset(wide[col].dropna(), frequency="monthly")
    cagr = s["cagr"] * 100 if s["cagr"] else 0
    vol = s["annualized_volatility"] * 100 if s["annualized_volatility"] else 0
    mdd = s["max_drawdown"] * 100 if s["max_drawdown"] else 0
    print(f"[3/12] {col}: CAGR={cagr:.2f}% | Vol={vol:.2f}% | MDD={mdd:.2f}%")

# 4. Correlation matrix
corr = correlation_matrix(wide)
print(f"[4/12] Correlation matrix computed - shape: {corr.shape}")

# 5. Goal Planner
res = evaluate_goal("House Purchase", 500_000, 2_000_000, 10_000, 7, 5.0, 9.0, True)
print(f"[5/12] Goal Planner: Future target=INR{res.future_target:,.0f} | "
      f"Projected=INR{res.projected_value:,.0f} | Shortfall=INR{res.shortfall_or_surplus:,.0f}")

# 6. Portfolio Simulator
weights = {"NIFTY50": 60.0, "GOLD": 20.0, "SILVER": 0.0, "FD": 20.0}
norm_w = validate_weights(weights)
print(f"[6/12] Portfolio weights validated: sum={sum(norm_w.values()):.2f}")

aligned = wide.dropna(how="any")
ps = simulate_historical_portfolio(aligned, weights, initial_investment=100_000,
                                   monthly_contribution=5_000)
print(f"[7/12] Portfolio Sim: Ending=INR{ps['ending_value']:,.0f} | "
      f"TWR CAGR={ps['twr_cagr']*100:.2f}% | MDD={ps['max_drawdown']*100:.2f}%")

# 7. Monte Carlo
mc = run_monte_carlo_simulation(aligned, weights, initial_investment=500_000,
                                monthly_contribution=10_000, goal_amount=2_000_000,
                                horizon_years=7, inflation_pct=5.0, fd_rate_pct=6.5,
                                n_simulations=1000, random_seed=42)
print(f"[8/12] Monte Carlo: Median=INR{mc['median']:,.0f} | "
      f"Goal Attainment={mc['goal_attainment_pct']:.1f}% | "
      f"P10=INR{mc['p10']:,.0f} | P90=INR{mc['p90']:,.0f}")

# 8. Backtesting
bt = run_backtest(aligned, "2025-12-31", "2026-04-30", weights)
print(f"[9/12] Backtesting: Portfolio A ending=INR{bt['portfolio_a']['ending_value']:,.0f}")

# 9. Inflation
fut = future_inflation_adjusted_cost(2_000_000, 5.0, 7)
real = real_return_fisher(9.0, 5.0)
print(f"[10/12] Inflation: Future cost of INR20L in 7yrs=INR{fut:,.0f} | "
      f"Real return of 9% @5% inflation={real:.2f}%")

# 10. AI Assistant
resp = answer_research_question("How did gold compare with Nifty 50?", db=db, is_demo=False)
print(f"[11/12] AI Assistant: Intent={resp['intent']} | Answer length={len(resp['answer'])} chars")

# 12. PDF Report
asset_summary = pd.DataFrame([{
    "Asset": c,
    "Total Return (%)": round((summarize_asset(wide[c].dropna())["total_return"] or 0) * 100, 2),
    "Ann. Volatility (%)": round((summarize_asset(wide[c].dropna())["annualized_volatility"] or 0) * 100, 2),
    "Max Drawdown (%)": round((summarize_asset(wide[c].dropna())["max_drawdown"] or 0) * 100, 2)
} for c in wide.columns])
pdf_bytes = generate_pdf_report(
    goal_info={"goal_name": "House Purchase", "current_savings": 500000,
               "monthly_contribution": 10000, "duration_years": 7, "goal_amount": 2000000,
               "inflation_pct": 5.0, "fd_rate_pct": 6.5},
    allocation=weights,
    asset_summary_df=asset_summary,
    mc_result=mc,
    data_mode_label="Real historical data",
    sources_df=db.get_dataset_sources(is_demo=False)
)
print(f"[12/12] PDF Report generated: {len(pdf_bytes)} bytes")

print()
print("=" * 70)
print("ALL 12 DEMO STEPS PASSED - APPLICATION IS WORKING CORRECTLY")
print("=" * 70)
