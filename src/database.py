"""
Phase 2 — SQLite Database Layer
Loads user-uploaded or synthetic data into a relational SQLite database.
"""

from __future__ import annotations

import sqlite3
import pandas as pd

REQUIRED_PROFILE_COLUMNS = {
    "sme_id", "sector", "region", "base_monthly_revenue_eur", "overdraft_limit_eur"
}
REQUIRED_TRANSACTION_COLUMNS = {
    "sme_id", "tx_date", "tx_type", "amount_eur", "is_returned_direct_debit"
}
REQUIRED_BALANCE_COLUMNS = {
    "sme_id", "balance_date", "end_of_day_balance_eur"
}


def validate_input_tables(
    sme_profiles: pd.DataFrame,
    transactions: pd.DataFrame,
    daily_balances: pd.DataFrame,
) -> list[str]:
    """Return validation errors if uploaded tables do not match the expected schema."""
    errors: list[str] = []
    checks = [
        ("sme_profiles", sme_profiles, REQUIRED_PROFILE_COLUMNS),
        ("transactions", transactions, REQUIRED_TRANSACTION_COLUMNS),
        ("daily_balances", daily_balances, REQUIRED_BALANCE_COLUMNS),
    ]
    for table_name, df, required in checks:
        missing = sorted(required - set(df.columns))
        if missing:
            errors.append(f"{table_name} is missing columns: {', '.join(missing)}")
    return errors


def create_sqlite_database(
    db_path: str,
    sme_profiles: pd.DataFrame,
    transactions: pd.DataFrame,
    daily_balances: pd.DataFrame,
) -> sqlite3.Connection:
    """Create a SQLite database with three relational tables and useful indexes."""
    conn = sqlite3.connect(db_path)
    sme_profiles.to_sql("sme_profiles", conn, if_exists="replace", index=False)
    transactions.to_sql("transactions", conn, if_exists="replace", index=False)
    daily_balances.to_sql("daily_balances", conn, if_exists="replace", index=False)

    conn.executescript(
        """
        CREATE INDEX IF NOT EXISTS idx_transactions_sme_date
            ON transactions(sme_id, tx_date);
        CREATE INDEX IF NOT EXISTS idx_transactions_type
            ON transactions(tx_type);
        CREATE INDEX IF NOT EXISTS idx_balances_sme_date
            ON daily_balances(sme_id, balance_date);
        CREATE INDEX IF NOT EXISTS idx_profiles_sme
            ON sme_profiles(sme_id);
        """
    )
    conn.commit()
    return conn
