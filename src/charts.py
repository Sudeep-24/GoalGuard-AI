"""Reusable Plotly chart builders with GoalGuard AI fintech styling."""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.express as px
import plotly.graph_objects as go

ASSET_COLORS = {
    "NIFTY50": "#0F172A",
    "GOLD": "#D97706",
    "SILVER": "#64748B",
    "FD": "#0D9488",
    "Portfolio A": "#0D9488",
    "Portfolio B": "#2563EB",
    "Contributions": "#94A3B8",
}

LAYOUT_DEFAULTS = dict(
    template="plotly_white",
    paper_bgcolor="rgba(0,0,0,0)",
    plot_bgcolor="#FFFFFF",
    font=dict(family="Inter, Segoe UI, sans-serif", color="#0F172A", size=12),
    margin=dict(l=45, r=25, t=56, b=70),
    legend=dict(orientation="h", yanchor="top", y=-0.20, xanchor="center", x=0.5),
)


def line_chart(
    df: pd.DataFrame,
    title: str,
    y_title: str,
    value_format: str = ",.0f",
) -> go.Figure:
    """Create a multi-series line chart from a date-indexed DataFrame."""
    fig = go.Figure()
    for col in df.columns:
        s = df[col].dropna()
        fig.add_trace(
            go.Scatter(
                x=s.index,
                y=s.values,
                mode="lines",
                name=str(col),
                line=dict(width=2.4, color=ASSET_COLORS.get(str(col))),
                hovertemplate=f"%{{x|%Y-%m-%d}}<br>{col}: %{{y:{value_format}}}<extra></extra>",
            )
        )
    fig.update_layout(title=title, xaxis_title="Date", yaxis_title=y_title, **LAYOUT_DEFAULTS)
    return fig


def bar_comparison_chart(
    df: pd.DataFrame,
    x_col: str,
    y_cols: list[str],
    title: str,
    y_title: str,
) -> go.Figure:
    """Create a grouped bar chart."""
    fig = go.Figure()
    for col in y_cols:
        fig.add_trace(
            go.Bar(
                x=df[x_col],
                y=df[col],
                name=col,
                marker_color=ASSET_COLORS.get(col, "#0D9488"),
            )
        )
    fig.update_layout(
        title=title, barmode="group", xaxis_title=x_col, yaxis_title=y_title, **LAYOUT_DEFAULTS
    )
    return fig


def return_histogram(returns_df: pd.DataFrame, title: str = "Monthly Return Distribution (%)") -> go.Figure:
    """Create overlaid histogram of monthly percentage returns."""
    fig = go.Figure()
    for col in returns_df.columns:
        vals = (returns_df[col].dropna() * 100.0).values
        fig.add_trace(
            go.Histogram(
                x=vals,
                name=str(col),
                opacity=0.65,
                marker_color=ASSET_COLORS.get(str(col)),
                nbinsx=20,
            )
        )
    fig.update_layout(
        title=title,
        barmode="overlay",
        xaxis_title="Monthly Return (%)",
        yaxis_title="Frequency",
        **LAYOUT_DEFAULTS,
    )
    return fig


def drawdown_chart(dd_df: pd.DataFrame, title: str = "Historical Drawdown (%)") -> go.Figure:
    """Plot drawdown series in percentage terms."""
    fig = go.Figure()
    for col in dd_df.columns:
        s = dd_df[col].dropna() * 100.0
        fig.add_trace(
            go.Scatter(
                x=s.index,
                y=s.values,
                mode="lines",
                fill="tozeroy",
                name=str(col),
                line=dict(width=1.8, color=ASSET_COLORS.get(str(col), "#E11D48")),
            )
        )
    fig.update_layout(
        title=title, xaxis_title="Date", yaxis_title="Drawdown (%)", **LAYOUT_DEFAULTS
    )
    return fig


def correlation_heatmap(corr_df: pd.DataFrame, title: str = "Asset Return Correlation") -> go.Figure:
    """Plot a correlation matrix heatmap."""
    fig = px.imshow(
        corr_df.round(2),
        text_auto=True,
        zmin=-1,
        zmax=1,
        color_continuous_scale=["#E11D48", "#F8FAFC", "#0D9488"],
        title=title,
    )
    fig.update_layout(**LAYOUT_DEFAULTS)
    return fig


def allocation_pie_chart(weights: dict[str, float], title: str = "Portfolio Allocation") -> go.Figure:
    """Plot portfolio weights as a donut chart."""
    labels = [k for k, v in weights.items() if v > 0]
    values = [weights[k] for k in labels]
    colors = [ASSET_COLORS.get(k, "#0D9488") for k in labels]
    fig = go.Figure(
        data=[
            go.Pie(
                labels=labels,
                values=values,
                hole=0.52,
                marker=dict(colors=colors),
                textinfo="label+percent",
            )
        ]
    )
    fig.update_layout(title=title, **LAYOUT_DEFAULTS)
    return fig


def monte_carlo_fan_chart(
    fan_df: pd.DataFrame,
    effective_goal: float,
    title: str = "Monte Carlo Wealth Projection Fan Chart",
) -> go.Figure:
    """Plot 10th-90th and 25th-75th percentile bands with median and goal line."""
    fig = go.Figure()
    x = fan_df["year"]

    # 10th to 90th band
    fig.add_trace(
        go.Scatter(
            x=pd.concat([x, x[::-1]]),
            y=pd.concat([fan_df["p90"], fan_df["p10"][::-1]]),
            fill="toself",
            fillcolor="rgba(13, 148, 136, 0.14)",
            line=dict(color="rgba(255,255,255,0)"),
            name="10th–90th Percentile",
        )
    )
    # 25th to 75th band
    fig.add_trace(
        go.Scatter(
            x=pd.concat([x, x[::-1]]),
            y=pd.concat([fan_df["p75"], fan_df["p25"][::-1]]),
            fill="toself",
            fillcolor="rgba(13, 148, 136, 0.28)",
            line=dict(color="rgba(255,255,255,0)"),
            name="25th–75th Percentile",
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x, y=fan_df["p50"], mode="lines", name="Median (50th)", line=dict(color="#0F172A", width=3)
        )
    )
    fig.add_trace(
        go.Scatter(
            x=x,
            y=fan_df["contributions"],
            mode="lines",
            name="Total Contributions",
            line=dict(color="#64748B", width=2, dash="dash"),
        )
    )
    fig.add_hline(
        y=effective_goal,
        line_dash="dot",
        line_color="#D97706",
        annotation_text=f"Goal Target: ₹{effective_goal:,.0f}",
        annotation_position="top left",
    )
    fig.update_layout(
        title=title,
        xaxis_title="Years",
        yaxis_title="Portfolio Value (₹)",
        **LAYOUT_DEFAULTS,
    )
    return fig


def final_wealth_histogram(
    final_wealth: np.ndarray,
    effective_goal: float,
    total_contributions: float,
    title: str = "Final Simulated Wealth Distribution",
) -> go.Figure:
    """Plot histogram of simulated terminal wealth with goal and contribution markers."""
    fig = go.Figure(
        data=[
            go.Histogram(
                x=final_wealth,
                nbinsx=45,
                marker_color="#0D9488",
                opacity=0.82,
                name="Simulated Outcomes",
            )
        ]
    )
    fig.add_vline(
        x=effective_goal,
        line_dash="dash",
        line_color="#D97706",
        annotation_text="Goal Target",
        annotation_position="top right",
    )
    fig.add_vline(
        x=total_contributions,
        line_dash="dot",
        line_color="#64748B",
        annotation_text="Contributions",
        annotation_position="top left",
    )
    fig.update_layout(
        title=title,
        xaxis_title="Final Portfolio Value (₹)",
        yaxis_title="Simulation Count",
        **LAYOUT_DEFAULTS,
    )
    return fig


def sensitivity_heatmap(
    z_matrix: pd.DataFrame,
    title: str = "Goal Surplus / Shortfall Sensitivity (₹)",
    x_title: str = "Time Horizon (Years)",
    y_title: str = "Monthly Contribution (₹)",
) -> go.Figure:
    """Plot a 2D sensitivity heatmap for goal surplus/shortfall."""
    fig = px.imshow(
        z_matrix,
        text_auto=",.0f",
        color_continuous_scale=["#E11D48", "#FEF3C7", "#0D9488"],
        color_continuous_midpoint=0,
        title=title,
        labels=dict(x=x_title, y=y_title, color="Surplus/Shortfall (₹)"),
    )
    fig.update_layout(**LAYOUT_DEFAULTS)
    return fig
