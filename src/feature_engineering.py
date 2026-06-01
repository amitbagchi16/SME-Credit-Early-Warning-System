"""
Phase 3 — SQL Feature Engineering with CTEs
The central part of this project. Features are produced using readable SQL CTE chains.
"""

from __future__ import annotations

import sqlite3
import pandas as pd


def build_features_with_sql(conn: sqlite3.Connection) -> pd.DataFrame:
    """
    Build early warning indicators using SQL CTEs.

    Features:
    - revenue_drop_pct
    - overdraft_strain_ratio_60d
    - returned_dd_weighted_score
    - returned_dd_count_90d
    - balance_volatility_ratio_30d
    - average_balance_30d
    """
    query = """
    WITH
    portfolio_as_of AS (
        SELECT MAX(balance_date) AS as_of_date
        FROM daily_balances
    ),

    profile_base AS (
        SELECT
            sme_id,
            sector,
            region,
            base_monthly_revenue_eur,
            overdraft_limit_eur,
            COALESCE(distress_archetype, 'Uploaded data') AS distress_archetype
        FROM sme_profiles
    ),

    credit_inflows AS (
        SELECT
            t.sme_id,
            SUM(CASE
                WHEN t.tx_type = 'Credit'
                 AND DATE(t.tx_date) > DATE(p.as_of_date, '-30 day')
                THEN t.amount_eur ELSE 0 END
            ) AS credit_last_30d_eur,

            SUM(CASE
                WHEN t.tx_type = 'Credit'
                 AND DATE(t.tx_date) > DATE(p.as_of_date, '-120 day')
                 AND DATE(t.tx_date) <= DATE(p.as_of_date, '-30 day')
                THEN t.amount_eur ELSE 0 END
            ) / 3.0 AS trailing_90d_monthly_avg_credit_eur
        FROM transactions t
        CROSS JOIN portfolio_as_of p
        GROUP BY t.sme_id
    ),

    revenue_drop_feature AS (
        SELECT
            sme_id,
            credit_last_30d_eur,
            trailing_90d_monthly_avg_credit_eur,
            CASE
                WHEN trailing_90d_monthly_avg_credit_eur IS NULL
                  OR trailing_90d_monthly_avg_credit_eur = 0
                THEN 0
                ELSE
                  100.0 * (trailing_90d_monthly_avg_credit_eur - credit_last_30d_eur)
                  / trailing_90d_monthly_avg_credit_eur
            END AS revenue_drop_pct
        FROM credit_inflows
    ),

    overdraft_strain_feature AS (
        SELECT
            b.sme_id,
            COUNT(CASE
                WHEN DATE(b.balance_date) > DATE(p.as_of_date, '-60 day')
                 AND b.end_of_day_balance_eur < -(0.95 * s.overdraft_limit_eur)
                THEN 1 END
            ) / 60.0 AS overdraft_strain_ratio_60d,

            COUNT(CASE
                WHEN DATE(b.balance_date) > DATE(p.as_of_date, '-60 day')
                 AND b.end_of_day_balance_eur < -(0.95 * s.overdraft_limit_eur)
                THEN 1 END
            ) AS overdraft_strain_days_60d
        FROM daily_balances b
        JOIN sme_profiles s ON s.sme_id = b.sme_id
        CROSS JOIN portfolio_as_of p
        GROUP BY b.sme_id
    ),

    returned_direct_debits AS (
        SELECT
            t.sme_id,
            SUM(CASE
                WHEN t.is_returned_direct_debit = 1
                 AND DATE(t.tx_date) > DATE(p.as_of_date, '-30 day')
                THEN 2.0
                WHEN t.is_returned_direct_debit = 1
                 AND DATE(t.tx_date) > DATE(p.as_of_date, '-90 day')
                 AND DATE(t.tx_date) <= DATE(p.as_of_date, '-30 day')
                THEN 1.0
                ELSE 0.0 END
            ) AS returned_dd_weighted_score,

            SUM(CASE
                WHEN t.is_returned_direct_debit = 1
                 AND DATE(t.tx_date) > DATE(p.as_of_date, '-90 day')
                THEN 1 ELSE 0 END
            ) AS returned_dd_count_90d
        FROM transactions t
        CROSS JOIN portfolio_as_of p
        GROUP BY t.sme_id
    ),

    balance_30d AS (
        SELECT
            b.sme_id,
            b.end_of_day_balance_eur
        FROM daily_balances b
        CROSS JOIN portfolio_as_of p
        WHERE DATE(b.balance_date) > DATE(p.as_of_date, '-30 day')
    ),

    balance_stats AS (
        SELECT
            sme_id,
            AVG(end_of_day_balance_eur) AS average_balance_30d,
            AVG(end_of_day_balance_eur * end_of_day_balance_eur)
              - AVG(end_of_day_balance_eur) * AVG(end_of_day_balance_eur) AS variance_balance_30d
        FROM balance_30d
        GROUP BY sme_id
    ),

    balance_volatility_feature AS (
        SELECT
            sme_id,
            average_balance_30d,
            CASE
                WHEN ABS(average_balance_30d) < 1 THEN 0
                ELSE SQRT(CASE WHEN variance_balance_30d < 0 THEN 0 ELSE variance_balance_30d END)
                     / ABS(average_balance_30d)
            END AS balance_volatility_ratio_30d
        FROM balance_stats
    ),

    final_feature_set AS (
        SELECT
            p.sme_id,
            p.sector,
            p.region,
            p.base_monthly_revenue_eur,
            p.overdraft_limit_eur,
            p.distress_archetype,
            COALESCE(r.revenue_drop_pct, 0) AS revenue_drop_pct,
            COALESCE(o.overdraft_strain_ratio_60d, 0) AS overdraft_strain_ratio_60d,
            COALESCE(o.overdraft_strain_days_60d, 0) AS overdraft_strain_days_60d,
            COALESCE(d.returned_dd_weighted_score, 0) AS returned_dd_weighted_score,
            COALESCE(d.returned_dd_count_90d, 0) AS returned_dd_count_90d,
            COALESCE(v.balance_volatility_ratio_30d, 0) AS balance_volatility_ratio_30d,
            COALESCE(v.average_balance_30d, 0) AS average_balance_30d
        FROM profile_base p
        LEFT JOIN revenue_drop_feature r ON r.sme_id = p.sme_id
        LEFT JOIN overdraft_strain_feature o ON o.sme_id = p.sme_id
        LEFT JOIN returned_direct_debits d ON d.sme_id = p.sme_id
        LEFT JOIN balance_volatility_feature v ON v.sme_id = p.sme_id
    )

    SELECT *
    FROM final_feature_set
    ORDER BY sme_id;
    """
    return pd.read_sql_query(query, conn)


def get_feature_sql_text() -> str:
    """Returns the SQL concept note shown inside the app."""
    return """
This project intentionally makes SQL the centre of the application.
The uploaded or synthetic data is loaded into SQLite first, then risk indicators are created through a readable CTE chain:

1. portfolio_as_of — identifies the latest monitoring date.
2. credit_inflows — calculates recent and trailing credit inflows.
3. revenue_drop_feature — compares last 30 days against the prior 90-day monthly average.
4. overdraft_strain_feature — counts high overdraft utilisation days.
5. returned_direct_debits — applies recency-weighted failed direct debit severity.
6. balance_volatility_feature — measures unstable cash-flow behaviour.
7. final_feature_set — joins all early warning indicators to the SME dimension table.
"""
