"""Reusable financial and statistical metric calculations."""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy.optimize import brentq

PERIODS_PER_YEAR = {
    "monthly": 12,
    "daily": 252,
    "annual": 1,
}


def simple_returns(prices: pd.Series) -> pd.Series:
    """Calculate simple percentage returns from a price/index series."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if len(clean) < 2:
        return pd.Series(dtype=float)
    return clean.pct_change().dropna()


def log_returns(prices: pd.Series) -> pd.Series:
    """Calculate natural log returns from a positive price/index series."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    clean = clean[clean > 0]
    if len(clean) < 2:
        return pd.Series(dtype=float)
    return np.log(clean / clean.shift(1)).dropna()


def cumulative_return(prices: pd.Series) -> float | None:
    """Calculate total cumulative return (e.g. 0.25 for +25%)."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if len(clean) < 2 or clean.iloc[0] <= 0:
        return None
    return float((clean.iloc[-1] / clean.iloc[0]) - 1.0)


def normalized_growth(prices: pd.Series, base_amount: float = 100_000.0) -> pd.Series:
    """Scale a price series to represent growth of a base amount (default ₹1,00,000)."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if clean.empty or clean.iloc[0] <= 0:
        return pd.Series(dtype=float)
    return (clean / clean.iloc[0]) * base_amount


def calculate_cagr(
    start_value: float, end_value: float, years: float
) -> float | None:
    """Compute Compound Annual Growth Rate with zero-division and sign guards."""
    if start_value <= 0 or end_value <= 0 or years <= 0:
        return None
    return float((end_value / start_value) ** (1.0 / years) - 1.0)


def cagr_from_series(prices: pd.Series, frequency: str = "monthly") -> float | None:
    """Compute CAGR from a dated price series."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if len(clean) < 2:
        return None
    if isinstance(clean.index, pd.DatetimeIndex):
        days = (clean.index[-1] - clean.index[0]).days
        years = days / 365.25 if days > 0 else (len(clean) - 1) / PERIODS_PER_YEAR.get(frequency, 12)
    else:
        years = (len(clean) - 1) / PERIODS_PER_YEAR.get(frequency, 12)
    return calculate_cagr(float(clean.iloc[0]), float(clean.iloc[-1]), years)


def annualized_volatility(
    returns: pd.Series, frequency: str = "monthly"
) -> float | None:
    """Compute annualized sample standard deviation of returns."""
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if len(clean) < 2:
        return None
    scale = np.sqrt(PERIODS_PER_YEAR.get(frequency, 12))
    return float(clean.std(ddof=1) * scale)


def drawdown_series(prices: pd.Series) -> pd.Series:
    """Compute historical percentage drawdown series (0 to negative values)."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if clean.empty:
        return pd.Series(dtype=float)
    running_max = clean.cummax()
    running_max = running_max.replace(0, np.nan)
    return (clean / running_max) - 1.0


def max_drawdown(prices: pd.Series) -> float | None:
    """Compute maximum drawdown (negative float, e.g. -0.18 for -18%)."""
    dd = drawdown_series(prices)
    if dd.empty:
        return None
    return float(dd.min())


def rolling_returns(
    prices: pd.Series, window: int = 12
) -> pd.Series:
    """Compute rolling window simple returns."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if len(clean) <= window:
        return pd.Series(dtype=float)
    return (clean / clean.shift(window) - 1.0).dropna()


def rolling_volatility(
    returns: pd.Series, window: int = 6, frequency: str = "monthly"
) -> pd.Series:
    """Compute rolling annualized volatility."""
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if len(clean) < window:
        return pd.Series(dtype=float)
    scale = np.sqrt(PERIODS_PER_YEAR.get(frequency, 12))
    return (clean.rolling(window=window).std(ddof=1) * scale).dropna()


def annual_returns_table(prices: pd.Series) -> pd.DataFrame:
    """Compute calendar-year simple returns from a DatetimeIndex price series."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if clean.empty or not isinstance(clean.index, pd.DatetimeIndex):
        return pd.DataFrame(columns=["Year", "Return"])
    rets = simple_returns(clean)
    if rets.empty:
        return pd.DataFrame(columns=["Year", "Return"])
    yearly = (1.0 + rets).groupby(rets.index.year).prod() - 1.0
    return pd.DataFrame({"Year": yearly.index.astype(int), "Return": yearly.values})


def correlation_matrix(wide_prices: pd.DataFrame) -> pd.DataFrame:
    """Compute return correlation matrix on overlapping dates."""
    if wide_prices.empty or wide_prices.shape[1] < 2:
        return pd.DataFrame()
    aligned = wide_prices.dropna(how="any")
    if len(aligned) < 3:
        return pd.DataFrame()
    rets = aligned.pct_change().dropna()
    if len(rets) < 2:
        return pd.DataFrame()
    return rets.corr()


def sharpe_ratio(
    returns: pd.Series, risk_free_annual: float = 0.065, frequency: str = "monthly"
) -> float | None:
    """Compute annualized Sharpe ratio using a constant annual risk-free rate."""
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if len(clean) < 2:
        return None
    ppy = PERIODS_PER_YEAR.get(frequency, 12)
    rf_period = (1.0 + risk_free_annual) ** (1.0 / ppy) - 1.0
    excess = clean - rf_period
    std = excess.std(ddof=1)
    if std <= 0 or np.isnan(std):
        return None
    return float((excess.mean() / std) * np.sqrt(ppy))


def sortino_ratio(
    returns: pd.Series, risk_free_annual: float = 0.065, frequency: str = "monthly"
) -> float | None:
    """Compute annualized Sortino ratio penalizing only downside deviation below MAR."""
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if len(clean) < 2:
        return None
    ppy = PERIODS_PER_YEAR.get(frequency, 12)
    rf_period = (1.0 + risk_free_annual) ** (1.0 / ppy) - 1.0
    excess = clean - rf_period
    downside = np.minimum(excess.to_numpy(dtype=float), 0.0)
    downside_dev = np.sqrt(np.mean(downside**2))
    if downside_dev <= 0:
        return None
    return float((excess.mean() / downside_dev) * np.sqrt(ppy))


def calmar_ratio(prices: pd.Series, frequency: str = "monthly") -> float | None:
    """Compute Calmar ratio: CAGR divided by absolute Maximum Drawdown."""
    c = cagr_from_series(prices, frequency=frequency)
    mdd = max_drawdown(prices)
    if c is None or mdd is None or mdd >= 0:
        return None
    return float(c / abs(mdd))


def historical_var_cvar(
    returns: pd.Series, confidence: float = 0.95
) -> tuple[float | None, float | None]:
    """Compute historical period Value-at-Risk (VaR) and Conditional VaR (CVaR)."""
    clean = pd.to_numeric(returns, errors="coerce").dropna()
    if len(clean) < 2:
        return None, None
    alpha = (1.0 - confidence) * 100.0
    var_val = float(np.percentile(clean, alpha))
    tail = clean[clean <= var_val]
    cvar_val = float(tail.mean()) if not tail.empty else var_val
    return var_val, cvar_val


def calculate_xirr(
    cash_flows: list[tuple[pd.Timestamp, float]],
) -> float | None:
    """Compute annualized money-weighted XIRR from dated cash flows (negative=outflow, positive=inflow)."""
    if len(cash_flows) < 2:
        return None
    amounts = [cf[1] for cf in cash_flows]
    if not (any(a < 0 for a in amounts) and any(a > 0 for a in amounts)):
        return None

    t0 = pd.Timestamp(cash_flows[0][0])
    times = [(pd.Timestamp(dt) - t0).days / 365.25 for dt, _ in cash_flows]

    def npv(rate: float) -> float:
        return sum(amt / ((1.0 + rate) ** t) for amt, t in zip(amounts, times))

    try:
        return float(brentq(npv, -0.95, 10.0, xtol=1e-6))
    except ValueError:
        return None


def summarize_asset(
    prices: pd.Series, frequency: str = "monthly"
) -> dict[str, float | str | int | None]:
    """Compute comprehensive summary statistics for a single price series."""
    clean = pd.to_numeric(prices, errors="coerce").dropna()
    if len(clean) < 2:
        return {
            "observations": len(clean),
            "start_value": float(clean.iloc[0]) if len(clean) == 1 else None,
            "end_value": float(clean.iloc[-1]) if len(clean) == 1 else None,
            "total_return": None,
            "cagr": None,
            "annualized_volatility": None,
            "max_drawdown": None,
            "best_period": None,
            "best_period_date": None,
            "worst_period": None,
            "worst_period_date": None,
            "best_year": None,
            "best_year_label": None,
            "worst_year": None,
            "worst_year_label": None,
        }

    rets = simple_returns(clean)
    ann_tbl = annual_returns_table(clean)

    best_idx = rets.idxmax() if not rets.empty else None
    worst_idx = rets.idxmin() if not rets.empty else None

    best_year = None
    best_year_label = None
    worst_year = None
    worst_year_label = None
    if not ann_tbl.empty:
        by_row = ann_tbl.loc[ann_tbl["Return"].idxmax()]
        wy_row = ann_tbl.loc[ann_tbl["Return"].idxmin()]
        best_year = float(by_row["Return"])
        best_year_label = int(by_row["Year"])
        worst_year = float(wy_row["Return"])
        worst_year_label = int(wy_row["Year"])

    var_95, cvar_95 = historical_var_cvar(rets, confidence=0.95)

    return {
        "observations": int(len(clean)),
        "start_value": float(clean.iloc[0]),
        "end_value": float(clean.iloc[-1]),
        "total_return": cumulative_return(clean),
        "cagr": cagr_from_series(clean, frequency=frequency),
        "annualized_volatility": annualized_volatility(rets, frequency=frequency),
        "max_drawdown": max_drawdown(clean),
        "sharpe_ratio": sharpe_ratio(rets, frequency=frequency),
        "sortino_ratio": sortino_ratio(rets, frequency=frequency),
        "calmar_ratio": calmar_ratio(clean, frequency=frequency),
        "var_95": var_95,
        "cvar_95": cvar_95,
        "best_period": float(rets.max()) if not rets.empty else None,
        "best_period_date": best_idx.strftime("%Y-%m-%d") if hasattr(best_idx, "strftime") else str(best_idx),
        "worst_period": float(rets.min()) if not rets.empty else None,
        "worst_period_date": worst_idx.strftime("%Y-%m-%d") if hasattr(worst_idx, "strftime") else str(worst_idx),
        "best_year": best_year,
        "best_year_label": best_year_label,
        "worst_year": worst_year,
        "worst_year_label": worst_year_label,
    }
