# SME Credit Early Warning System

**SQL · Python · SQLite · Streamlit · scikit-learn**

This project is a SQL-focused SME credit monitoring application. It allows a user to generate synthetic Irish SME banking data or upload their own CSV files. The app then loads the data into SQLite, engineers early warning indicators using SQL CTEs, applies Isolation Forest anomaly detection, and exports clean CSV outputs for later Power BI dashboard development.

## Why this project matters

Banks and fintech lenders need early warning systems to monitor SME borrowers before formal default occurs. This project demonstrates a practical analyst workflow: relational data preparation, SQL-based feature engineering, machine learning risk scoring, and explainable risk prioritisation.

## Main features

- Synthetic data generation for Irish SME sectors: Retail, Hospitality, Construction, Professional Services, and Food & Beverage.
- Three-table relational structure:
  - `sme_profiles`
  - `transactions`
  - `daily_balances`
- SQLite database creation.
- SQL CTE feature engineering for:
  - revenue deterioration
  - overdraft strain
  - recency-weighted returned direct debits
  - balance volatility
- Isolation Forest anomaly scoring.
- Risk tier assignment:
  - Critical
  - Elevated Concern
  - Watchlist
  - Normal
- Analyst-readable explanation for each flagged SME.
- Downloadable CSV outputs for later Power BI dashboard development.

## Project structure

```text
sme-credit-early-warning-system/
│
├── app.py
├── requirements.txt
├── README.md
│
├── src/
│   ├── data_generator.py
│   ├── database.py
│   ├── feature_engineering.py
│   ├── model.py
│   └── utils.py
│
├── data/
└── outputs/
```

## How to run locally

```bash
pip install -r requirements.txt
streamlit run app.py
```

## Expected uploaded CSV schemas

### sme_profiles.csv

| Column | Description |
|---|---|
| sme_id | Unique SME identifier |
| sector | Business sector |
| region | Business region |
| base_monthly_revenue_eur | Monthly revenue estimate in euro |
| overdraft_limit_eur | Approved overdraft limit in euro |

### transactions.csv

| Column | Description |
|---|---|
| sme_id | SME identifier |
| tx_date | Transaction date |
| tx_type | Credit, Debit, or Returned Direct Debit |
| amount_eur | Transaction amount in euro |
| is_returned_direct_debit | 1 if returned direct debit, otherwise 0 |

### daily_balances.csv

| Column | Description |
|---|---|
| sme_id | SME identifier |
| balance_date | Balance date |
| end_of_day_balance_eur | End-of-day account balance in euro |

## Methodology note

The early warning indicators are designed to resemble a credit monitoring workflow where deteriorating revenue inflows, excessive overdraft utilisation, failed direct debit behaviour, and unstable cash balances can trigger analyst review. In a production banking environment, such early warning flags could support credit monitoring, portfolio review, arrears prevention, and IFRS 9 Stage 1 to Stage 2 migration assessment. This project is educational and uses synthetic data unless the user uploads their own portfolio data.

## Future enhancement

The next stage is to build a Power BI dashboard using the exported files:

- `ews_scores.csv`
- `sme_profiles.csv`
- `daily_balances.csv`
- `transactions_last_90_days.csv`
