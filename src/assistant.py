"""GoalGuard Research Assistant with local intent parsing and optional Ollama support."""

from __future__ import annotations

import json
import re
import urllib.request
from typing import Any

import pandas as pd

from src.database import DatabaseManager
from src.goal_calculator import additional_monthly_savings_needed, evaluate_goal
from src.inflation import future_inflation_adjusted_cost
from src.metrics import annual_returns_table, summarize_asset


DISCLAIMER = (
    "Educational research & simulation only — not licensed financial advice or a "
    "guarantee of future returns."
)


def try_ollama_polish(prompt: str, context_facts: str, model: str = "llama3.2") -> str | None:
    """Optionally enhance explanation using a local Ollama server if running."""
    try:
        payload = json.dumps(
            {
                "model": model,
                "prompt": (
                    "You are GoalGuard Research Assistant (educational only, never give buy/sell advice). "
                    f"Using ONLY these verified facts:\n{context_facts}\n\n"
                    f"Answer the user question concisely: {prompt}"
                ),
                "stream": False,
            }
        ).encode("utf-8")
        req = urllib.request.Request(
            "http://localhost:11434/api/generate",
            data=payload,
            headers={"Content-Type": "application/json"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            return data.get("response")
    except Exception:
        return None


def parse_intent(query: str) -> str:
    """Classify user question into a deterministic analytics intent."""
    q = query.lower().strip()
    if any(k in q for k in ("buy", "sell", "which stock", "recommend me", "should i invest in")):
        return "advisory_refusal"
    if any(k in q for k in ("compare", "saved scenario", "scenarios")):
        if "scenario" in q:
            return "compare_scenarios"
    if any(k in q for k in ("monte carlo", "simulation", "percentile", "attainment")):
        return "explain_monte_carlo"
    if any(k in q for k in ("additional monthly", "shortfall", "increase monthly", "save more")):
        return "savings_sensitivity"
    if any(k in q for k in ("inflation", "purchasing power")):
        return "inflation_impact"
    if any(k in q for k in ("worst year", "best year", "worst month", "best month")):
        return "extremes"
    if any(k in q for k in ("volatility", "volatile", "riskiest", "less volatile")):
        return "volatility_compare"
    if any(k in q for k in ("drawdown", "drop", "crash")):
        return "drawdown_explain"
    if any(k in q for k in ("gold", "silver", "nifty", "compare")):
        return "asset_compare"
    return "general_summary"


def answer_research_question(
    query: str,
    db: DatabaseManager,
    is_demo: bool = False,
    session_context: dict[str, Any] | None = None,
    use_ollama: bool = False,
) -> dict[str, Any]:
    """Answer a user question strictly from SQLite data and analytics functions."""
    if not query.strip():
        return {
            "answer": "Please enter a question about historical assets, inflation, scenarios, or your goal simulation.",
            "table": None,
            "chart_df": None,
            "intent": "empty",
        }

    intent = parse_intent(query)
    ctx = session_context or {}
    wide = db.get_wide_prices(frequency="monthly", is_demo=is_demo)
    inf_df = db.get_inflation_history(is_demo=is_demo)
    data_label = "Simulated demo data" if is_demo else "Real historical data"

    if intent == "advisory_refusal":
        return {
            "answer": (
                "I cannot provide personalized buy/sell instructions or act as a registered financial adviser. "
                "I can, however, compare historical risk/return metrics, explain drawdowns, or simulate how "
                "different allocations and monthly savings affect your goal under explicit assumptions.\n\n"
                f"*{DISCLAIMER}*"
            ),
            "table": None,
            "chart_df": None,
            "intent": intent,
        }

    if wide.empty:
        return {
            "answer": "No historical price data is currently available in the database. Please import a dataset in Dataset Manager.",
            "table": None,
            "chart_df": None,
            "intent": intent,
        }

    if intent == "asset_compare":
        # Compare Gold vs Nifty 50 (or all available) on overlapping dates
        cols = [c for c in ("GOLD", "NIFTY50", "SILVER") if c in wide.columns]
        if "gold" in query.lower() and "nifty" in query.lower() and {"GOLD", "NIFTY50"}.issubset(wide.columns):
            cols = ["GOLD", "NIFTY50"]
        aligned = wide[cols].dropna(how="any")
        if len(aligned) < 2:
            return {
                "answer": f"Insufficient overlapping monthly observations across {cols} in {data_label}.",
                "table": None,
                "chart_df": None,
                "intent": intent,
            }
        rows = []
        for c in cols:
            s = summarize_asset(aligned[c], frequency="monthly")
            rows.append(
                {
                    "Asset": c,
                    "Total Return (%)": round((s["total_return"] or 0.0) * 100, 2),
                    "Ann. Volatility (%)": round((s["annualized_volatility"] or 0.0) * 100, 2),
                    "Max Drawdown (%)": round((s["max_drawdown"] or 0.0) * 100, 2),
                }
            )
        tbl = pd.DataFrame(rows)
        d0 = aligned.index[0].strftime("%Y-%m-%d")
        d1 = aligned.index[-1].strftime("%Y-%m-%d")
        answer = (
            f"**Historical Comparison ({data_label}) — Overlapping Period: {d0} to {d1} ({len(aligned)} months)**\n\n"
            f"- Note: Gold & Silver are RBI monthly averages; Nifty 50 is Price Index (dividends excluded).\n"
            f"- Over this aligned window, **{tbl.loc[tbl['Total Return (%)'].idxmax(), 'Asset']}** recorded the highest cumulative return "
            f"({tbl['Total Return (%)'].max():.2f}%).\n\n*{DISCLAIMER}*"
        )
        norm_df = (aligned / aligned.iloc[0]) * 100_000.0
        return {"answer": answer, "table": tbl, "chart_df": norm_df, "intent": intent}

    if intent == "volatility_compare":
        rows = []
        for c in wide.columns:
            ser = wide[c].dropna()
            if len(ser) >= 2:
                s = summarize_asset(ser, frequency="monthly")
                rows.append(
                    {
                        "Asset": c,
                        "Start Date": ser.index[0].strftime("%Y-%m-%d"),
                        "End Date": ser.index[-1].strftime("%Y-%m-%d"),
                        "Months": len(ser),
                        "Ann. Volatility (%)": round((s["annualized_volatility"] or 0.0) * 100, 2),
                    }
                )
        tbl = pd.DataFrame(rows)
        highest = tbl.loc[tbl["Ann. Volatility (%)"].idxmax()]
        lowest = tbl.loc[tbl["Ann. Volatility (%)"].idxmin()]
        answer = (
            f"**Historical Volatility ({data_label}, full available series per asset)**\n\n"
            f"- Highest historical annualized volatility: **{highest['Asset']}** ({highest['Ann. Volatility (%)']:.2f}% over {highest['Start Date']} to {highest['End Date']}).\n"
            f"- Lowest historical annualized volatility: **{lowest['Asset']}** ({lowest['Ann. Volatility (%)']:.2f}% over {lowest['Start Date']} to {lowest['End Date']}).\n\n"
            f"*{DISCLAIMER}*"
        )
        return {"answer": answer, "table": tbl, "chart_df": None, "intent": intent}

    if intent == "extremes":
        target_asset = "SILVER" if "silver" in query.lower() else ("GOLD" if "gold" in query.lower() else ("NIFTY50" if "nifty" in query.lower() else wide.columns[0]))
        if target_asset not in wide.columns:
            return {"answer": f"Asset {target_asset} is not available in the active dataset.", "table": None, "chart_df": None, "intent": intent}
        ser = wide[target_asset].dropna()
        s = summarize_asset(ser, frequency="monthly")
        ann = annual_returns_table(ser)
        ann_disp = ann.copy()
        if not ann_disp.empty:
            ann_disp["Return (%)"] = (ann_disp["Return"] * 100).round(2)
            ann_disp = ann_disp[["Year", "Return (%)"]]
        answer = (
            f"**{target_asset} Historical Extremes ({data_label}: {ser.index[0].strftime('%Y-%m-%d')} to {ser.index[-1].strftime('%Y-%m-%d')})**\n\n"
            f"- **Worst Month:** {(s['worst_period'] or 0)*100:.2f}% ({s['worst_period_date']})\n"
            f"- **Best Month:** {(s['best_period'] or 0)*100:.2f}% ({s['best_period_date']})\n"
            f"- **Worst Calendar Year (partial/full):** {(s['worst_year'] or 0)*100:.2f}% ({s['worst_year_label']})\n"
            f"- **Best Calendar Year (partial/full):** {(s['best_year'] or 0)*100:.2f}% ({s['best_year_label']})\n\n"
            f"*{DISCLAIMER}*"
        )
        return {"answer": answer, "table": ann_disp if not ann_disp.empty else None, "chart_df": None, "intent": intent}

    if intent == "drawdown_explain":
        rows = []
        for c in wide.columns:
            ser = wide[c].dropna()
            if len(ser) >= 2:
                s = summarize_asset(ser, frequency="monthly")
                rows.append(
                    {
                        "Asset": c,
                        "Coverage": f"{ser.index[0].strftime('%Y-%m-%d')} to {ser.index[-1].strftime('%Y-%m-%d')}",
                        "Max Drawdown (%)": round((s["max_drawdown"] or 0.0) * 100, 2),
                    }
                )
        tbl = pd.DataFrame(rows)
        answer = (
            f"**Drawdown Summary ({data_label})**\n\n"
            "A drawdown measures the peak-to-trough percentage decline before a new peak is reached. "
            "Portfolios with higher allocations to volatile assets (such as Silver or Equities) experience deeper drawdowns during market corrections.\n\n"
            f"*{DISCLAIMER}*"
        )
        return {"answer": answer, "table": tbl, "chart_df": None, "intent": intent}

    if intent == "inflation_impact":
        target = float(ctx.get("goal_amount", 2_000_000.0))
        years = int(ctx.get("duration_years", 7))
        inf_pct = float(ctx.get("inflation_pct", 5.0))
        fut = future_inflation_adjusted_cost(target, inf_pct, years)
        latest_hist = ""
        if not inf_df.empty:
            last_row = inf_df.iloc[-1]
            latest_hist = f"Latest official annual India CPI inflation in DB: **{last_row['inflation_pct']:.2f}%** ({int(last_row['year'])})."
        answer = (
            f"**Inflation Impact on Your Goal (Assumed Future Inflation: {inf_pct:.2f}% p.a.)**\n\n"
            f"- Today's target of **₹{target:,.0f}** grows to **₹{fut:,.0f}** in {years} years.\n"
            f"- Inflation adds **₹{fut - target:,.0f}** to the required nominal corpus.\n"
            f"- {latest_hist}\n\n*{DISCLAIMER}*"
        )
        return {"answer": answer, "table": None, "chart_df": None, "intent": intent}

    if intent == "savings_sensitivity":
        cur = float(ctx.get("current_savings", 500_000.0))
        monthly = float(ctx.get("monthly_contribution", 10_000.0))
        target = float(ctx.get("goal_amount", 2_000_000.0))
        years = int(ctx.get("duration_years", 7))
        inf_pct = float(ctx.get("inflation_pct", 5.0))
        exp_ret = float(ctx.get("expected_return_pct", 9.0))
        res = evaluate_goal("Goal", cur, target, monthly, years, inf_pct, exp_ret, True)
        boosted = evaluate_goal("Goal (+₹5,000/mo)", cur, target, monthly + 5000.0, years, inf_pct, exp_ret, True)
        answer = (
            f"**Monthly Savings Sensitivity (Assumptions: {exp_ret:.1f}% return, {inf_pct:.1f}% inflation, {years} yrs)**\n\n"
            f"- Future inflation-adjusted target: **₹{res.future_target:,.0f}**\n"
            f"- Projected value at ₹{monthly:,.0f}/month: **₹{res.projected_value:,.0f}** "
            f"({'Surplus' if res.is_funded else 'Shortfall'} of ₹{abs(res.shortfall_or_surplus):,.0f})\n"
            f"- Additional monthly saving needed to close shortfall: **₹{res.additional_monthly_savings_needed:,.0f}/month**\n"
            f"- If you increase monthly savings by ₹5,000 (to ₹{monthly+5000:,.0f}/mo), projected value rises to **₹{boosted.projected_value:,.0f}**.\n\n"
            f"*{DISCLAIMER}*"
        )
        return {"answer": answer, "table": None, "chart_df": None, "intent": intent}

    if intent == "explain_monte_carlo":
        mc = ctx.get("last_mc_result")
        if not mc:
            return {
                "answer": "No Monte Carlo simulation has been run in this session yet. Open the **Monte Carlo Simulation** page and click **Run Simulation** first.",
                "table": None,
                "chart_df": None,
                "intent": intent,
            }
        answer = (
            f"**Latest Monte Carlo Simulation Summary (Simulated Outcomes — Not Guaranteed)**\n\n"
            f"- Method: {mc['method']}\n"
            f"- Median final wealth: **₹{mc['median']:,.0f}** (10th pct: ₹{mc['p10']:,.0f} | 90th pct: ₹{mc['p90']:,.0f})\n"
            f"- Effective target: **₹{mc['effective_goal']:,.0f}**\n"
            f"- Estimated goal attainment frequency: **{mc['goal_attainment_pct']:.1f}%**\n"
            f"- Estimated probability of ending below total contributions: **{mc['prob_below_contributions_pct']:.1f}%**\n\n"
            f"*{DISCLAIMER}*"
        )
        return {"answer": answer, "table": None, "chart_df": None, "intent": intent}

    if intent == "compare_scenarios":
        scen_df = db.get_saved_scenarios()
        if scen_df.empty:
            return {
                "answer": "No saved scenarios found in SQLite. Save at least one scenario in **Portfolio Simulator** or **Monte Carlo Simulation**.",
                "table": None,
                "chart_df": None,
                "intent": intent,
            }
        cols = ["scenario_name", "duration_years", "goal_amount", "median_final_value", "goal_attainment_pct"]
        tbl = scen_df[cols].copy()
        answer = f"**Saved Scenarios Comparison ({len(tbl)} scenarios in SQLite)**\n\n*{DISCLAIMER}*"
        return {"answer": answer, "table": tbl, "chart_df": None, "intent": intent}

    # General summary fallback
    rows = []
    for c in wide.columns:
        ser = wide[c].dropna()
        if len(ser) >= 2:
            s = summarize_asset(ser, frequency="monthly")
            rows.append(
                {
                    "Asset": c,
                    "Coverage": f"{ser.index[0].strftime('%Y-%m-%d')} to {ser.index[-1].strftime('%Y-%m-%d')}",
                    "Total Return (%)": round((s["total_return"] or 0.0) * 100, 2),
                    "Ann. Volatility (%)": round((s["annualized_volatility"] or 0.0) * 100, 2),
                    "Max Drawdown (%)": round((s["max_drawdown"] or 0.0) * 100, 2),
                }
            )
    tbl = pd.DataFrame(rows)
    answer = (
        f"**GoalGuard Research Assistant ({data_label})**\n\n"
        "Here is a summary of available assets in the database. Ask me specific questions such as "
        "*'How did gold compare with Nifty 50?'*, *'What was silver's worst year?'*, or *'How does inflation affect my goal?'*.\n\n"
        f"*{DISCLAIMER}*"
    )
    if use_ollama and not tbl.empty:
        polished = try_ollama_polish(query, tbl.to_string(index=False))
        if polished:
            answer = f"{polished}\n\n*{DISCLAIMER}*"
    return {"answer": answer, "table": tbl, "chart_df": None, "intent": intent}
