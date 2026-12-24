"""ReportLab PDF financial research report generator."""

from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from typing import Any

import pandas as pd
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def _styled_table(data: list[list[Any]], col_widths: list[float] | None = None) -> Table:
    tbl = Table(data, colWidths=col_widths)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#0F172A")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#CBD5E1")),
                ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, colors.HexColor("#F8FAFC")]),
                ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                ("LEFTPADDING", (0, 0), (-1, -1), 6),
                ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("TOPPADDING", (0, 0), (-1, -1), 5),
                ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
            ]
        )
    )
    return tbl


def generate_pdf_report(
    goal_info: dict[str, Any],
    allocation: dict[str, float],
    asset_summary_df: pd.DataFrame,
    mc_result: dict[str, Any] | None,
    data_mode_label: str,
    sources_df: pd.DataFrame,
) -> bytes:
    """Build a multi-section PDF research report and return raw PDF bytes."""
    buf = BytesIO()
    doc = SimpleDocTemplate(
        buf,
        pagesize=A4,
        rightMargin=0.6 * inch,
        leftMargin=0.6 * inch,
        topMargin=0.6 * inch,
        bottomMargin=0.6 * inch,
    )
    styles = getSampleStyleSheet()
    title_style = ParagraphStyle(
        "GGTitle", parent=styles["Title"], fontSize=20, textColor=colors.HexColor("#0F172A"), spaceAfter=4
    )
    h2_style = ParagraphStyle(
        "GGH2", parent=styles["Heading2"], fontSize=13, textColor=colors.HexColor("#0D9488"), spaceBefore=12, spaceAfter=6
    )
    body = styles["BodyText"]
    body.fontSize = 9.5
    body.leading = 13

    story: list[Any] = []
    now_str = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")

    story.append(Paragraph("GoalGuard AI — Financial Research & Simulation Report", title_style))
    story.append(Paragraph(f"Generated: {now_str} | Data Mode: {data_mode_label}", body))
    story.append(Spacer(1, 10))

    # 1. Goal & Assumptions
    story.append(Paragraph("1. Financial Goal & Planning Assumptions", h2_style))
    goal_rows = [
        ["Parameter", "Value"],
        ["Goal Name", str(goal_info.get("goal_name", "Financial Goal"))],
        ["Current Savings", f"INR {goal_info.get('current_savings', 0):,.0f}"],
        ["Monthly Contribution", f"INR {goal_info.get('monthly_contribution', 0):,.0f}"],
        ["Time Horizon", f"{goal_info.get('duration_years', 7)} years"],
        ["Target Amount (Input)", f"INR {goal_info.get('goal_amount', 0):,.0f}"],
        ["Inflation Assumption", f"{goal_info.get('inflation_pct', 5.0):.2f}% p.a."],
        ["FD Rate Assumption", f"{goal_info.get('fd_rate_pct', 6.5):.2f}% p.a."],
    ]
    story.append(_styled_table(goal_rows, col_widths=[2.4 * inch, 4.4 * inch]))

    # 2. Portfolio Allocation
    story.append(Paragraph("2. Selected Hypothetical Portfolio Allocation", h2_style))
    alloc_rows = [["Asset Sleeve", "Weight (%)"]]
    for k, v in allocation.items():
        alloc_rows.append([k, f"{v:.1f}%"])
    story.append(_styled_table(alloc_rows, col_widths=[2.4 * inch, 4.4 * inch]))

    # 3. Historical Asset Comparison
    story.append(Paragraph("3. Historical Asset Comparison", h2_style))
    if not asset_summary_df.empty:
        tbl_data = [list(asset_summary_df.columns)] + asset_summary_df.astype(str).values.tolist()
        story.append(_styled_table(tbl_data))
    else:
        story.append(Paragraph("No historical asset comparison data available.", body))

    # 4. Monte Carlo Simulation Results
    story.append(Paragraph("4. Monte Carlo Simulation Outcomes", h2_style))
    if mc_result:
        mc_rows = [
            ["Simulation Metric", "Value"],
            ["Method", str(mc_result.get("method", "Block Bootstrap"))],
            ["Effective Future Goal Target", f"INR {mc_result.get('effective_goal', 0):,.0f}"],
            ["Total Contributions", f"INR {mc_result.get('total_contributions', 0):,.0f}"],
            ["Median Final Value (50th Pct)", f"INR {mc_result.get('median', 0):,.0f}"],
            ["Downside (10th Percentile)", f"INR {mc_result.get('p10', 0):,.0f}"],
            ["Upside (90th Percentile)", f"INR {mc_result.get('p90', 0):,.0f}"],
            ["Estimated Goal Attainment Frequency", f"{mc_result.get('goal_attainment_pct', 0):.1f}%"],
            ["Prob. Below Total Contributions", f"{mc_result.get('prob_below_contributions_pct', 0):.1f}%"],
        ]
        story.append(_styled_table(mc_rows, col_widths=[2.8 * inch, 4.0 * inch]))
        if mc_result.get("warning"):
            story.append(Spacer(1, 6))
            story.append(Paragraph(f"<b>Sample Warning:</b> {mc_result['warning']}", body))
    else:
        story.append(Paragraph("No Monte Carlo simulation was attached to this report.", body))

    # 5. Data Sources & Limitations
    story.append(Paragraph("5. Data Sources & Methodological Limitations", h2_style))
    if not sources_df.empty:
        src_cols = [c for c in ["dataset_name", "source_name", "frequency", "date_start", "date_end"] if c in sources_df.columns]
        src_sub = sources_df[src_cols].copy()
        src_data = [src_cols] + src_sub.astype(str).values.tolist()
        story.append(_styled_table(src_data))
    story.append(Spacer(1, 6))
    story.append(
        Paragraph(
            "<b>Limitations:</b> RBI Gold and Silver figures represent monthly average domestic prices rather than month-end closes. "
            "Nifty 50 data is a Price Index (excluding dividends), not a Total Return Index. World Bank CPI inflation is annual. "
            "SBI Fixed Deposit rates are dated offers and are not applied retroactively to historical periods.",
            body,
        )
    )
    story.append(Spacer(1, 8))
    story.append(
        Paragraph(
            "<b>Educational Disclaimer:</b> GoalGuard AI is an educational research and simulation tool. "
            "It does not provide licensed financial advice, personalized buy/sell recommendations, or guaranteed investment returns.",
            body,
        )
    )

    doc.build(story)
    return buf.getvalue()
