/* ============================================================
   SME Credit Early Warning System
   SQL Feature Engineering Pipeline
   ------------------------------------------------------------
   Purpose:
   This query creates early warning credit risk indicators for
   SME accounts using a structured SQL CTE pipeline.

   Main indicators:
   1. Revenue drop over the last 30 days vs trailing 90-day average
   2. Overdraft strain based on days near overdraft limit
   3. Returned direct debit recency-weighted severity score
   4. Balance volatility over the last 30 days

   This SQL file is included separately to demonstrate the SQL
   feature engineering logic used by the Streamlit application.
   ============================================================ */


WITH portfolio_as_of AS (
    SELECT
        MAX(balance_date) AS as_of_date
    FROM daily_balances
),

profile_base AS (
    SELECT
        sme_id,
        business_name,
        sector,
        region,
        overdraft_limit_eur
    FROM sme_profiles
),

credit_inflows AS (
    SELECT
        t.sme_id,
        SUM(CASE
            WHEN t.tx_type = 'Credit'
             AND t.tx_date >= DATE(p.as_of_date, '-30 day')
            THEN t.amount_eur
            ELSE 0
        END) AS credit_inflow_last_30d,

        SUM(CASE
            WHEN t.tx_type = 'Credit'
             AND t.tx_date >= DATE(p.as_of_date, '-90 day')
            THEN t.amount_eur
            ELSE 0
        END) / 3.0 AS avg_credit_inflow_trailing_90d
    FROM transactions t
    CROSS JOIN portfolio_as_of p
    GROUP BY t.sme_id
),

revenue_drop_feature AS (
    SELECT
        sme_id,
        credit_inflow_last_30d,
        avg_credit_inflow_trailing_90d,
        CASE
            WHEN avg_credit_inflow_trailing_90d > 0
            THEN
                (avg_credit_inflow_trailing_90d - credit_inflow_last_30d)
                / avg_credit_inflow_trailing_90d
            ELSE 0
        END AS revenue_drop_pct
    FROM credit_inflows
),

overdraft_strain_feature AS (
    SELECT
        d.sme_id,
        COUNT(
            CASE
                WHEN d.end_of_day_balance_eur < -(0.95 * s.overdraft_limit_eur)
                THEN 1
            END
        ) / 60.0 AS overdraft_strain_ratio,

        COUNT(
            CASE
                WHEN d.end_of_day_balance_eur < -(0.95 * s.overdraft_limit_eur)
                THEN 1
            END
        ) AS overdraft_strain_days_60d
    FROM daily_balances d
    JOIN sme_profiles s
        ON d.sme_id = s.sme_id
    CROSS JOIN portfolio_as_of p
    WHERE d.balance_date >= DATE(p.as_of_date, '-60 day')
    GROUP BY d.sme_id
),

returned_direct_debits AS (
    SELECT
        t.sme_id,
        SUM(
            CASE
                WHEN t.tx_type = 'Returned Direct Debit'
                 AND t.tx_date >= DATE(p.as_of_date, '-30 day')
                THEN 2.0

                WHEN t.tx_type = 'Returned Direct Debit'
                 AND t.tx_date >= DATE(p.as_of_date, '-90 day')
                THEN 1.0

                ELSE 0
            END
        ) AS returned_dd_weighted_score,

        COUNT(
            CASE
                WHEN t.tx_type = 'Returned Direct Debit'
                 AND t.tx_date >= DATE(p.as_of_date, '-90 day')
                THEN 1
            END
        ) AS returned_dd_count_90d
    FROM transactions t
    CROSS JOIN portfolio_as_of p
    GROUP BY t.sme_id
),

balance_30d AS (
    SELECT
        d.sme_id,
        d.end_of_day_balance_eur
    FROM daily_balances d
    CROSS JOIN portfolio_as_of p
    WHERE d.balance_date >= DATE(p.as_of_date, '-30 day')
),

balance_stats AS (
    SELECT
        sme_id,
        AVG(end_of_day_balance_eur) AS avg_balance_30d,
        AVG(end_of_day_balance_eur * end_of_day_balance_eur) AS avg_squared_balance_30d
    FROM balance_30d
    GROUP BY sme_id
),

balance_volatility_feature AS (
    SELECT
        sme_id,
        CASE
            WHEN ABS(avg_balance_30d) > 0
            THEN
                SQRT(
                    avg_squared_balance_30d
                    - (avg_balance_30d * avg_balance_30d)
                ) / ABS(avg_balance_30d)
            ELSE 0
        END AS balance_volatility_30d
    FROM balance_stats
),

final_feature_set AS (
    SELECT
        p.sme_id,
        p.business_name,
        p.sector,
        p.region,
        p.overdraft_limit_eur,

        COALESCE(r.revenue_drop_pct, 0) AS revenue_drop_pct,
        COALESCE(o.overdraft_strain_ratio, 0) AS overdraft_strain_ratio,
        COALESCE(o.overdraft_strain_days_60d, 0) AS overdraft_strain_days_60d,
        COALESCE(dd.returned_dd_weighted_score, 0) AS returned_dd_weighted_score,
        COALESCE(dd.returned_dd_count_90d, 0) AS returned_dd_count_90d,
        COALESCE(b.balance_volatility_30d, 0) AS balance_volatility_30d

    FROM profile_base p
    LEFT JOIN revenue_drop_feature r
        ON p.sme_id = r.sme_id
    LEFT JOIN overdraft_strain_feature o
        ON p.sme_id = o.sme_id
    LEFT JOIN returned_direct_debits dd
        ON p.sme_id = dd.sme_id
    LEFT JOIN balance_volatility_feature b
        ON p.sme_id = b.sme_id
)

SELECT *
FROM final_feature_set
ORDER BY revenue_drop_pct DESC,
         overdraft_strain_ratio DESC,
         returned_dd_weighted_score DESC;
