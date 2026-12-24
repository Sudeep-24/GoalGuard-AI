"""Generate reproducible synthetic demo datasets as a fallback when real data is absent."""

from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd

DEMO_DIR = Path(__file__).resolve().parent.parent / "data" / "demo"


def generate_demo_datasets(
    output_dir: Path | None = None, seed: int = 42
) -> dict[str, pd.DataFrame]:
    """Generate deterministic synthetic monthly asset, inflation, and FD demo datasets."""
    out = Path(output_dir) if output_dir else DEMO_DIR
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(seed)

    dates = pd.date_range("2020-01-31", "2025-12-31", freq="ME")
    n = len(dates)

    # Correlated monthly returns for synthetic demo (clearly labeled simulated)
    means = np.array([0.010, 0.008, 0.009])  # Nifty, Gold, Silver
    cov = np.array(
        [
            [0.0020, -0.0002, 0.0003],
            [-0.0002, 0.0012, 0.0014],
            [0.0003, 0.0014, 0.0035],
        ]
    )
    rets = rng.multivariate_normal(means, cov, size=n)

    nifty_prices = 12000.0 * np.cumprod(1.0 + rets[:, 0])
    gold_prices = 40000.0 * np.cumprod(1.0 + rets[:, 1])
    silver_prices = 47000.0 * np.cumprod(1.0 + rets[:, 2])

    demo_prices = pd.DataFrame(
        {
            "date": dates,
            "NIFTY50": np.round(nifty_prices, 2),
            "GOLD": np.round(gold_prices, 2),
            "SILVER": np.round(silver_prices, 2),
        }
    )
    demo_prices.to_csv(out / "demo_monthly_prices.csv", index=False)

    years = np.arange(2015, 2026)
    inf_vals = np.round(rng.normal(5.2, 1.1, size=len(years)).clip(2.0, 8.5), 2)
    demo_inflation = pd.DataFrame(
        {
            "country_code": "IND",
            "country_name": "India (Demo)",
            "year": years,
            "inflation_pct": inf_vals,
            "frequency": "annual",
            "indicator_code": "DEMO.CPI",
            "indicator_name": "Simulated Demo Annual Inflation (%)",
        }
    )
    demo_inflation.to_csv(out / "demo_inflation.csv", index=False)

    demo_fd = pd.DataFrame(
        [
            {
                "bank_name": "Demo Bank",
                "scheme_name": "Simulated Retail FD",
                "effective_date": "2025-01-01",
                "tenure_label": "1 Year to less than 2 years",
                "min_days": 365,
                "max_days": 729,
                "customer_category": "General Public",
                "annual_rate_pct": 6.50,
                "deposit_tier": "Below Rs. 3 crore",
                "is_callable": True,
                "notes": "Simulated demo rate",
            },
            {
                "bank_name": "Demo Bank",
                "scheme_name": "Simulated Retail FD",
                "effective_date": "2025-01-01",
                "tenure_label": "1 Year to less than 2 years",
                "min_days": 365,
                "max_days": 729,
                "customer_category": "Senior Citizen",
                "annual_rate_pct": 7.00,
                "deposit_tier": "Below Rs. 3 crore",
                "is_callable": True,
                "notes": "Simulated demo rate",
            },
        ]
    )
    demo_fd.to_csv(out / "demo_fd_rates.csv", index=False)

    return {
        "prices": demo_prices,
        "inflation": demo_inflation,
        "fd_rates": demo_fd,
    }


if __name__ == "__main__":
    generate_demo_datasets()
    print("Generated reproducible demo datasets in", DEMO_DIR)
