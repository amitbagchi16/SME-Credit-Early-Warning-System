# SME Credit Early Warning System

**SQL · Python · SQLite · Streamlit · scikit-learn**

A SQL-focused SME credit monitoring web application that allows users to generate synthetic Irish SME banking data or upload their own CSV files. The application loads the data into a SQLite relational database, engineers early warning indicators using SQL CTEs, applies Isolation Forest anomaly detection, and exports clean CSV outputs for later Power BI dashboard development.

## Live Application

Try the live application here:

https://sme-credit-early-warning-system-3ymb8frlifaqqnwqtuhyxb.streamlit.app/

## Why this project matters

Banks, fintech lenders, and credit risk teams need early warning systems to monitor SME borrowers before formal default occurs. This project demonstrates a practical credit risk analyst workflow: relational data preparation, SQL-based feature engineering, anomaly detection, risk tiering, and explainable risk prioritisation.

The project is designed to reflect the type of portfolio monitoring process used in SME lending environments, where analysts need to identify deteriorating accounts early and prioritise intervention.

## Main features

* Synthetic data generation for Irish SME sectors:

  * Retail
  * Hospitality
  * Construction
  * Professional Services
  * Food & Beverage
* Three-table relational data structure:

  * `sme_profiles`
  * `transactions`
  * `daily_balances`
* SQLite database creation from generated or uploaded data.
* SQL CTE feature engineering for early warning indicators:

  * revenue deterioration
  * overdraft strain
  * recency-weighted returned direct debits
  * balance volatility
* Isolation Forest anomaly scoring using scikit-learn.
* Risk tier assignment:

  * Critical
  * Elevated Concern
  * Watchlist
  * Normal
* Analyst-readable explanation for each flagged SME.
* Downloadable CSV outputs for later Power BI dashboard development.

## SQL Feature Engineering

The main SQL feature engineering pipeline is available in:

`sql/feature_engineering.sql`

The SQL logic uses a structured CTE chain to calculate early warning indicators from the relational database. The key indicators include:

* comparison of recent credit inflows against trailing average revenue
* overdraft strain based on days near the approved overdraft limit
* recency-weighted returned direct debit severity
* balance volatility based on recent end-of-day balances

The same SQL logic is integrated into the Streamlit application through SQLite.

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
├── sql/
│   └── feature_engineering.sql
│
├── data/
└── outputs/
```

## How the application works

```text
User uploads CSV files or generates synthetic SME data
        ↓
Application creates a SQLite relational database
        ↓
SQL CTE pipeline engineers early warning features
        ↓
Isolation Forest identifies unusual SME risk patterns
        ↓
Risk tiers and explanations are generated
        ↓
Clean CSV outputs are exported for Power BI
```

## How to run locally

Clone the repository and install the required packages:

```bash
pip install -r requirements.txt
```

Run the Streamlit application:

```bash
streamlit run app.py
```

## Expected uploaded CSV schemas

Users can either generate synthetic data inside the app or upload their own CSV files using the following structure.

### `sme_profiles.csv`

| Column                     | Description                       |
| -------------------------- | --------------------------------- |
| `sme_id`                   | Unique SME identifier             |
| `business_name`            | Name of the SME                   |
| `sector`                   | Business sector                   |
| `region`                   | Business region                   |
| `base_monthly_revenue_eur` | Estimated monthly revenue in euro |
| `overdraft_limit_eur`      | Approved overdraft limit in euro  |

### `transactions.csv`

| Column                     | Description                             |
| -------------------------- | --------------------------------------- |
| `sme_id`                   | SME identifier                          |
| `tx_date`                  | Transaction date                        |
| `tx_type`                  | Credit, Debit, or Returned Direct Debit |
| `amount_eur`               | Transaction amount in euro              |
| `is_returned_direct_debit` | 1 if returned direct debit, otherwise 0 |

### `daily_balances.csv`

| Column                   | Description                        |
| ------------------------ | ---------------------------------- |
| `sme_id`                 | SME identifier                     |
| `balance_date`           | Balance date                       |
| `end_of_day_balance_eur` | End-of-day account balance in euro |

## Outputs

The application produces Power BI-ready CSV outputs, including:

* `ews_scores.csv`
* `sme_profiles.csv`
* `daily_balances.csv`
* `transactions_last_90_days.csv`

These files can be used to build a Power BI dashboard with portfolio-level risk monitoring and SME-level drillthrough analysis.

## Methodology note

The early warning indicators are designed to resemble a credit monitoring workflow where deteriorating revenue inflows, excessive overdraft utilisation, failed direct debit behaviour, and unstable cash balances can trigger analyst review.

In a production banking environment, these early warning flags could support credit monitoring, portfolio review, arrears prevention, and IFRS 9 Stage 1 to Stage 2 migration assessment. This project is educational and uses synthetic data unless the user uploads their own portfolio data.

## Future enhancement

The next stage of this project is to build a Power BI dashboard using the exported CSV files. The dashboard will include:

* portfolio-level risk overview
* sector and region-based risk segmentation
* risk tier distribution
* top high-risk SME queue
* SME-level drillthrough analysis
* balance and returned direct debit trend visualisation

Once completed, the Power BI dashboard can be embedded into the Streamlit application to create a complete end-to-end credit risk analytics portfolio project.

## Project positioning

This project is relevant for roles such as:

* Credit Risk Analyst
* Business Analyst
* Data Analyst
* Risk Analytics Analyst
* Financial Services Analyst
* Credit Portfolio Monitoring Analyst

It combines practical banking domain knowledge with SQL, Python, machine learning, and dashboard-ready analytics.

- `daily_balances.csv`
- `transactions_last_90_days.csv`
