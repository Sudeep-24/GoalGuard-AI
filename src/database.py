"""SQLite database management for GoalGuard AI."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator

import pandas as pd

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "goalguard.db"


class DatabaseManager:
    """Manages SQLite persistence for market data, metadata, scenarios, and simulations."""

    def __init__(self, db_path: str | Path | None = None) -> None:
        self.db_path = Path(db_path) if db_path else DEFAULT_DB_PATH
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self.init_db()

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """Yield a SQLite connection with row factory and foreign keys enabled."""
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        try:
            yield conn
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def init_db(self) -> None:
        """Create all required tables if they do not already exist."""
        schema_sql = """
        CREATE TABLE IF NOT EXISTS assets (
            asset_code TEXT PRIMARY KEY,
            asset_name TEXT NOT NULL,
            category TEXT NOT NULL,
            unit TEXT NOT NULL,
            frequency TEXT NOT NULL,
            price_basis TEXT NOT NULL,
            is_total_return INTEGER NOT NULL DEFAULT 0,
            is_demo INTEGER NOT NULL DEFAULT 0,
            source_name TEXT NOT NULL,
            notes TEXT
        );

        CREATE TABLE IF NOT EXISTS price_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            asset_code TEXT NOT NULL,
            obs_date TEXT NOT NULL,
            price REAL NOT NULL,
            open_price REAL,
            high_price REAL,
            low_price REAL,
            frequency TEXT NOT NULL,
            price_basis TEXT NOT NULL,
            unit TEXT NOT NULL,
            is_demo INTEGER NOT NULL DEFAULT 0,
            source_name TEXT NOT NULL,
            UNIQUE(asset_code, obs_date, frequency, is_demo),
            FOREIGN KEY (asset_code) REFERENCES assets(asset_code) ON DELETE CASCADE
        );

        CREATE INDEX IF NOT EXISTS idx_price_asset_date
            ON price_history(asset_code, frequency, is_demo, obs_date);

        CREATE TABLE IF NOT EXISTS inflation_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            country_code TEXT NOT NULL,
            country_name TEXT NOT NULL,
            year INTEGER NOT NULL,
            inflation_pct REAL NOT NULL,
            frequency TEXT NOT NULL DEFAULT 'annual',
            indicator_code TEXT,
            indicator_name TEXT,
            is_demo INTEGER NOT NULL DEFAULT 0,
            source_name TEXT NOT NULL,
            UNIQUE(country_code, year, is_demo)
        );

        CREATE TABLE IF NOT EXISTS fd_rates (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            bank_name TEXT NOT NULL,
            scheme_name TEXT NOT NULL,
            effective_date TEXT NOT NULL,
            tenure_label TEXT NOT NULL,
            min_days INTEGER,
            max_days INTEGER,
            customer_category TEXT NOT NULL,
            annual_rate_pct REAL NOT NULL,
            deposit_tier TEXT NOT NULL DEFAULT 'Below Rs. 3 crore',
            is_callable INTEGER NOT NULL DEFAULT 1,
            is_demo INTEGER NOT NULL DEFAULT 0,
            source_name TEXT NOT NULL,
            notes TEXT,
            UNIQUE(bank_name, scheme_name, effective_date, tenure_label, customer_category, is_demo)
        );

        CREATE TABLE IF NOT EXISTS dataset_sources (
            dataset_key TEXT PRIMARY KEY,
            dataset_name TEXT NOT NULL,
            source_name TEXT NOT NULL,
            file_name TEXT NOT NULL,
            frequency TEXT NOT NULL,
            unit TEXT NOT NULL,
            date_start TEXT,
            date_end TEXT,
            observation_count INTEGER NOT NULL DEFAULT 0,
            is_demo INTEGER NOT NULL DEFAULT 0,
            last_imported_at TEXT NOT NULL,
            quality_summary_json TEXT
        );

        CREATE TABLE IF NOT EXISTS import_history (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            dataset_key TEXT NOT NULL,
            file_name TEXT NOT NULL,
            source_name TEXT NOT NULL,
            original_rows INTEGER NOT NULL,
            cleaned_rows INTEGER NOT NULL,
            duplicates_removed INTEGER NOT NULL DEFAULT 0,
            missing_values_count INTEGER NOT NULL DEFAULT 0,
            invalid_rows_removed INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL,
            warnings_json TEXT,
            imported_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS saved_scenarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scenario_name TEXT NOT NULL UNIQUE,
            goal_name TEXT NOT NULL,
            initial_savings REAL NOT NULL,
            monthly_contribution REAL NOT NULL,
            duration_years INTEGER NOT NULL,
            goal_amount REAL NOT NULL,
            target_in_todays_money INTEGER NOT NULL DEFAULT 1,
            inflation_pct REAL NOT NULL,
            fd_rate_pct REAL NOT NULL,
            weight_nifty REAL NOT NULL,
            weight_gold REAL NOT NULL,
            weight_silver REAL NOT NULL,
            weight_fd REAL NOT NULL,
            rebalance_freq TEXT NOT NULL DEFAULT 'Annual',
            n_simulations INTEGER NOT NULL DEFAULT 5000,
            random_seed INTEGER NOT NULL DEFAULT 42,
            median_final_value REAL,
            p10_final_value REAL,
            p90_final_value REAL,
            goal_attainment_pct REAL,
            hist_volatility_pct REAL,
            hist_max_drawdown_pct REAL,
            notes TEXT,
            created_at TEXT NOT NULL
        );

        CREATE TABLE IF NOT EXISTS simulation_runs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            scenario_name TEXT,
            n_simulations INTEGER NOT NULL,
            horizon_years INTEGER NOT NULL,
            initial_savings REAL NOT NULL,
            monthly_contribution REAL NOT NULL,
            goal_amount REAL NOT NULL,
            weights_json TEXT NOT NULL,
            inflation_pct REAL NOT NULL,
            fd_rate_pct REAL NOT NULL,
            random_seed INTEGER NOT NULL,
            median_final_value REAL NOT NULL,
            p10_final_value REAL NOT NULL,
            p90_final_value REAL NOT NULL,
            goal_attainment_pct REAL NOT NULL,
            prob_below_contributions_pct REAL NOT NULL,
            data_mode TEXT NOT NULL,
            created_at TEXT NOT NULL
        );
        """
        with self.connect() as conn:
            conn.executescript(schema_sql)

    def upsert_asset(
        self,
        asset_code: str,
        asset_name: str,
        category: str,
        unit: str,
        frequency: str,
        price_basis: str,
        is_total_return: bool,
        is_demo: bool,
        source_name: str,
        notes: str = "",
    ) -> None:
        """Insert or update asset metadata."""
        sql = """
        INSERT INTO assets (
            asset_code, asset_name, category, unit, frequency,
            price_basis, is_total_return, is_demo, source_name, notes
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(asset_code) DO UPDATE SET
            asset_name = excluded.asset_name,
            category = excluded.category,
            unit = excluded.unit,
            frequency = excluded.frequency,
            price_basis = excluded.price_basis,
            is_total_return = excluded.is_total_return,
            is_demo = excluded.is_demo,
            source_name = excluded.source_name,
            notes = excluded.notes;
        """
        with self.connect() as conn:
            conn.execute(
                sql,
                (
                    asset_code,
                    asset_name,
                    category,
                    unit,
                    frequency,
                    price_basis,
                    int(is_total_return),
                    int(is_demo),
                    source_name,
                    notes,
                ),
            )

    def replace_price_history(
        self,
        asset_code: str,
        df: pd.DataFrame,
        frequency: str,
        price_basis: str,
        unit: str,
        is_demo: bool,
        source_name: str,
    ) -> int:
        """Replace price history for an asset/frequency/mode using parameterized batch insert."""
        if df.empty:
            return 0
        with self.connect() as conn:
            conn.execute(
                "DELETE FROM price_history WHERE asset_code = ? AND frequency = ? AND is_demo = ?",
                (asset_code, frequency, int(is_demo)),
            )
            rows = []
            for _, row in df.iterrows():
                obs_date = pd.to_datetime(row["date"]).strftime("%Y-%m-%d")
                rows.append(
                    (
                        asset_code,
                        obs_date,
                        float(row["price"]),
                        float(row["open"]) if "open" in row and pd.notna(row["open"]) else None,
                        float(row["high"]) if "high" in row and pd.notna(row["high"]) else None,
                        float(row["low"]) if "low" in row and pd.notna(row["low"]) else None,
                        frequency,
                        price_basis,
                        unit,
                        int(is_demo),
                        source_name,
                    )
                )
            conn.executemany(
                """
                INSERT OR REPLACE INTO price_history (
                    asset_code, obs_date, price, open_price, high_price, low_price,
                    frequency, price_basis, unit, is_demo, source_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            return len(rows)

    def replace_inflation_history(
        self, df: pd.DataFrame, is_demo: bool, source_name: str
    ) -> int:
        """Replace annual inflation observations for the given mode."""
        if df.empty:
            return 0
        with self.connect() as conn:
            conn.execute("DELETE FROM inflation_history WHERE is_demo = ?", (int(is_demo),))
            rows = [
                (
                    str(row.get("country_code", "IND")),
                    str(row.get("country_name", "India")),
                    int(row["year"]),
                    float(row["inflation_pct"]),
                    "annual",
                    str(row.get("indicator_code", "FP.CPI.TOTL.ZG")),
                    str(row.get("indicator_name", "Inflation, consumer prices (annual %)")),
                    int(is_demo),
                    source_name,
                )
                for _, row in df.iterrows()
            ]
            conn.executemany(
                """
                INSERT OR REPLACE INTO inflation_history (
                    country_code, country_name, year, inflation_pct, frequency,
                    indicator_code, indicator_name, is_demo, source_name
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            return len(rows)

    def replace_fd_rates(
        self, df: pd.DataFrame, is_demo: bool, source_name: str
    ) -> int:
        """Replace FD rate offers for the given mode."""
        if df.empty:
            return 0
        with self.connect() as conn:
            conn.execute("DELETE FROM fd_rates WHERE is_demo = ?", (int(is_demo),))
            rows = [
                (
                    str(row["bank_name"]),
                    str(row.get("scheme_name", "Retail Domestic Term Deposit")),
                    pd.to_datetime(row["effective_date"]).strftime("%Y-%m-%d"),
                    str(row["tenure_label"]),
                    int(row["min_days"]) if pd.notna(row.get("min_days")) else None,
                    int(row["max_days"]) if pd.notna(row.get("max_days")) else None,
                    str(row["customer_category"]),
                    float(row["annual_rate_pct"]),
                    str(row.get("deposit_tier", "Below Rs. 3 crore")),
                    int(bool(row.get("is_callable", True))),
                    int(is_demo),
                    source_name,
                    str(row.get("notes", "")),
                )
                for _, row in df.iterrows()
            ]
            conn.executemany(
                """
                INSERT OR REPLACE INTO fd_rates (
                    bank_name, scheme_name, effective_date, tenure_label, min_days, max_days,
                    customer_category, annual_rate_pct, deposit_tier, is_callable,
                    is_demo, source_name, notes
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                rows,
            )
            return len(rows)

    def upsert_dataset_source(
        self,
        dataset_key: str,
        dataset_name: str,
        source_name: str,
        file_name: str,
        frequency: str,
        unit: str,
        date_start: str | None,
        date_end: str | None,
        observation_count: int,
        is_demo: bool,
        quality_summary: dict[str, Any] | None = None,
    ) -> None:
        """Store dataset metadata and quality summary."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO dataset_sources (
                    dataset_key, dataset_name, source_name, file_name, frequency, unit,
                    date_start, date_end, observation_count, is_demo, last_imported_at, quality_summary_json
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                ON CONFLICT(dataset_key) DO UPDATE SET
                    dataset_name = excluded.dataset_name,
                    source_name = excluded.source_name,
                    file_name = excluded.file_name,
                    frequency = excluded.frequency,
                    unit = excluded.unit,
                    date_start = excluded.date_start,
                    date_end = excluded.date_end,
                    observation_count = excluded.observation_count,
                    is_demo = excluded.is_demo,
                    last_imported_at = excluded.last_imported_at,
                    quality_summary_json = excluded.quality_summary_json;
                """,
                (
                    dataset_key,
                    dataset_name,
                    source_name,
                    file_name,
                    frequency,
                    unit,
                    date_start,
                    date_end,
                    observation_count,
                    int(is_demo),
                    now_iso,
                    json.dumps(quality_summary or {}),
                ),
            )

    def log_import(
        self,
        dataset_key: str,
        file_name: str,
        source_name: str,
        original_rows: int,
        cleaned_rows: int,
        duplicates_removed: int,
        missing_values_count: int,
        invalid_rows_removed: int,
        status: str,
        warnings: list[str] | None = None,
    ) -> None:
        """Insert a record into import_history."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO import_history (
                    dataset_key, file_name, source_name, original_rows, cleaned_rows,
                    duplicates_removed, missing_values_count, invalid_rows_removed,
                    status, warnings_json, imported_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    dataset_key,
                    file_name,
                    source_name,
                    original_rows,
                    cleaned_rows,
                    duplicates_removed,
                    missing_values_count,
                    invalid_rows_removed,
                    status,
                    json.dumps(warnings or []),
                    now_iso,
                ),
            )

    def get_price_history(
        self,
        asset_codes: list[str] | None = None,
        frequency: str = "monthly",
        is_demo: bool = False,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """Retrieve price history filtered by assets, frequency, mode, and date range."""
        clauses = ["frequency = ?", "is_demo = ?"]
        params: list[Any] = [frequency, int(is_demo)]

        if asset_codes:
            placeholders = ",".join("?" for _ in asset_codes)
            clauses.append(f"asset_code IN ({placeholders})")
            params.extend(asset_codes)
        if start_date:
            clauses.append("obs_date >= ?")
            params.append(start_date)
        if end_date:
            clauses.append("obs_date <= ?")
            params.append(end_date)

        sql = f"""
        SELECT asset_code, obs_date AS date, price, open_price, high_price, low_price,
               frequency, price_basis, unit, source_name
        FROM price_history
        WHERE {' AND '.join(clauses)}
        ORDER BY obs_date ASC, asset_code ASC
        """
        with self.connect() as conn:
            df = pd.read_sql_query(sql, conn, params=params)
        if not df.empty:
            df["date"] = pd.to_datetime(df["date"])
        return df

    def get_wide_prices(
        self,
        asset_codes: list[str] | None = None,
        frequency: str = "monthly",
        is_demo: bool = False,
        start_date: str | None = None,
        end_date: str | None = None,
    ) -> pd.DataFrame:
        """Return a date-indexed DataFrame with one column per asset_code."""
        df = self.get_price_history(
            asset_codes=asset_codes,
            frequency=frequency,
            is_demo=is_demo,
            start_date=start_date,
            end_date=end_date,
        )
        if df.empty:
            return pd.DataFrame()
        wide = df.pivot(index="date", columns="asset_code", values="price").sort_index()
        wide.columns.name = None
        return wide

    def get_assets(self, is_demo: bool | None = None) -> pd.DataFrame:
        """Return asset metadata table."""
        sql = "SELECT * FROM assets"
        params: list[Any] = []
        if is_demo is not None:
            sql += " WHERE is_demo = ?"
            params.append(int(is_demo))
        sql += " ORDER BY asset_code"
        with self.connect() as conn:
            return pd.read_sql_query(sql, conn, params=params)

    def get_inflation_history(self, is_demo: bool = False) -> pd.DataFrame:
        """Return annual inflation history ordered by year."""
        sql = """
        SELECT country_code, country_name, year, inflation_pct, frequency,
               indicator_code, indicator_name, source_name
        FROM inflation_history
        WHERE is_demo = ?
        ORDER BY year ASC
        """
        with self.connect() as conn:
            return pd.read_sql_query(sql, conn, params=[int(is_demo)])

    def get_fd_rates(self, is_demo: bool = False) -> pd.DataFrame:
        """Return FD rate offers ordered by category and tenure."""
        sql = """
        SELECT bank_name, scheme_name, effective_date, tenure_label, min_days, max_days,
               customer_category, annual_rate_pct, deposit_tier, is_callable, source_name, notes
        FROM fd_rates
        WHERE is_demo = ?
        ORDER BY customer_category ASC, min_days ASC, tenure_label ASC
        """
        with self.connect() as conn:
            return pd.read_sql_query(sql, conn, params=[int(is_demo)])

    def get_dataset_sources(self, is_demo: bool | None = None) -> pd.DataFrame:
        """Return dataset source metadata."""
        sql = "SELECT * FROM dataset_sources"
        params: list[Any] = []
        if is_demo is not None:
            sql += " WHERE is_demo = ?"
            params.append(int(is_demo))
        sql += " ORDER BY dataset_key ASC"
        with self.connect() as conn:
            return pd.read_sql_query(sql, conn, params=params)

    def get_import_history(self, limit: int = 50) -> pd.DataFrame:
        """Return recent import history records."""
        sql = "SELECT * FROM import_history ORDER BY id DESC LIMIT ?"
        with self.connect() as conn:
            return pd.read_sql_query(sql, conn, params=[limit])

    def has_real_data(self) -> bool:
        """Check whether real price history exists in the database."""
        with self.connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM price_history WHERE is_demo = 0"
            ).fetchone()
            return bool(row and row["cnt"] > 0)

    def has_demo_data(self) -> bool:
        """Check whether demo price history exists in the database."""
        with self.connect() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM price_history WHERE is_demo = 1"
            ).fetchone()
            return bool(row and row["cnt"] > 0)

    def get_latest_observation_date(self, is_demo: bool = False) -> str | None:
        """Return the latest observation date across price history."""
        with self.connect() as conn:
            row = conn.execute(
                "SELECT MAX(obs_date) AS max_date FROM price_history WHERE is_demo = ?",
                (int(is_demo),),
            ).fetchone()
            return row["max_date"] if row and row["max_date"] else None

    def save_scenario(self, scenario: dict[str, Any]) -> int:
        """Insert or update a named portfolio/goal scenario."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        sql = """
        INSERT INTO saved_scenarios (
            scenario_name, goal_name, initial_savings, monthly_contribution, duration_years,
            goal_amount, target_in_todays_money, inflation_pct, fd_rate_pct,
            weight_nifty, weight_gold, weight_silver, weight_fd, rebalance_freq,
            n_simulations, random_seed, median_final_value, p10_final_value,
            p90_final_value, goal_attainment_pct, hist_volatility_pct,
            hist_max_drawdown_pct, notes, created_at
        ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        ON CONFLICT(scenario_name) DO UPDATE SET
            goal_name = excluded.goal_name,
            initial_savings = excluded.initial_savings,
            monthly_contribution = excluded.monthly_contribution,
            duration_years = excluded.duration_years,
            goal_amount = excluded.goal_amount,
            target_in_todays_money = excluded.target_in_todays_money,
            inflation_pct = excluded.inflation_pct,
            fd_rate_pct = excluded.fd_rate_pct,
            weight_nifty = excluded.weight_nifty,
            weight_gold = excluded.weight_gold,
            weight_silver = excluded.weight_silver,
            weight_fd = excluded.weight_fd,
            rebalance_freq = excluded.rebalance_freq,
            n_simulations = excluded.n_simulations,
            random_seed = excluded.random_seed,
            median_final_value = excluded.median_final_value,
            p10_final_value = excluded.p10_final_value,
            p90_final_value = excluded.p90_final_value,
            goal_attainment_pct = excluded.goal_attainment_pct,
            hist_volatility_pct = excluded.hist_volatility_pct,
            hist_max_drawdown_pct = excluded.hist_max_drawdown_pct,
            notes = excluded.notes,
            created_at = excluded.created_at;
        """
        with self.connect() as conn:
            cur = conn.execute(
                sql,
                (
                    scenario["scenario_name"],
                    scenario.get("goal_name", "Financial Goal"),
                    float(scenario["initial_savings"]),
                    float(scenario["monthly_contribution"]),
                    int(scenario["duration_years"]),
                    float(scenario["goal_amount"]),
                    int(bool(scenario.get("target_in_todays_money", True))),
                    float(scenario["inflation_pct"]),
                    float(scenario["fd_rate_pct"]),
                    float(scenario["weight_nifty"]),
                    float(scenario["weight_gold"]),
                    float(scenario["weight_silver"]),
                    float(scenario["weight_fd"]),
                    str(scenario.get("rebalance_freq", "Annual")),
                    int(scenario.get("n_simulations", 5000)),
                    int(scenario.get("random_seed", 42)),
                    scenario.get("median_final_value"),
                    scenario.get("p10_final_value"),
                    scenario.get("p90_final_value"),
                    scenario.get("goal_attainment_pct"),
                    scenario.get("hist_volatility_pct"),
                    scenario.get("hist_max_drawdown_pct"),
                    scenario.get("notes", ""),
                    now_iso,
                ),
            )
            return int(cur.lastrowid or 0)

    def get_saved_scenarios(self) -> pd.DataFrame:
        """Return all saved scenarios ordered by most recent."""
        with self.connect() as conn:
            return pd.read_sql_query(
                "SELECT * FROM saved_scenarios ORDER BY id DESC", conn
            )

    def delete_scenario(self, scenario_name: str) -> bool:
        """Delete a saved scenario by name."""
        with self.connect() as conn:
            cur = conn.execute(
                "DELETE FROM saved_scenarios WHERE scenario_name = ?",
                (scenario_name,),
            )
            return cur.rowcount > 0

    def log_simulation_run(self, run_info: dict[str, Any]) -> None:
        """Record a Monte Carlo simulation run."""
        now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M:%S UTC")
        with self.connect() as conn:
            conn.execute(
                """
                INSERT INTO simulation_runs (
                    scenario_name, n_simulations, horizon_years, initial_savings,
                    monthly_contribution, goal_amount, weights_json, inflation_pct,
                    fd_rate_pct, random_seed, median_final_value, p10_final_value,
                    p90_final_value, goal_attainment_pct, prob_below_contributions_pct,
                    data_mode, created_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    run_info.get("scenario_name"),
                    int(run_info["n_simulations"]),
                    int(run_info["horizon_years"]),
                    float(run_info["initial_savings"]),
                    float(run_info["monthly_contribution"]),
                    float(run_info["goal_amount"]),
                    json.dumps(run_info["weights"]),
                    float(run_info["inflation_pct"]),
                    float(run_info["fd_rate_pct"]),
                    int(run_info["random_seed"]),
                    float(run_info["median_final_value"]),
                    float(run_info["p10_final_value"]),
                    float(run_info["p90_final_value"]),
                    float(run_info["goal_attainment_pct"]),
                    float(run_info["prob_below_contributions_pct"]),
                    str(run_info["data_mode"]),
                    now_iso,
                ),
            )
