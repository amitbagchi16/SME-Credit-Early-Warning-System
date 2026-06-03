"""
SME Credit Early Warning System
SQL-focused Streamlit web application for SME portfolio monitoring.

Core workflow:
1. Load a fixed synthetic SME portfolio by default.
2. Optionally generate a new synthetic portfolio or upload user CSV files.
3. Load data into SQLite.
4. Build early warning indicators with SQL CTEs.
5. Score SMEs with Isolation Forest.
6. Export clean CSV outputs for later Power BI work.

Important portfolio design:
- The default fixed sample portfolio uses a fixed random seed.
- This makes the Streamlit app summary consistent with a Power BI dashboard
  built from the same exported sample data.
"""

from __future__ import annotations

import os
import sqlite3
import tempfile
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from src.data_generator import generate_synthetic_data
from src.database import create_sqlite_database, validate_input_tables
from src.feature_engineering import build_features_with_sql, get_feature_sql_text
from src.model import score_smes, create_explanation
from src.utils import build_export_zip, dataframe_to_csv_bytes

st.set_page_config(
    page_title="SME Credit Early Warning System",
    page_icon="🏦",
    layout="wide",
)

RISK_ORDER = ["Critical", "Elevated Concern", "Watchlist", "Normal"]

# Fixed sample settings.
# Use this same exported portfolio for the Power BI dashboard.
FIXED_SAMPLE_N_SMES = 200
FIXED_SAMPLE_DAYS = 180
FIXED_SAMPLE_SEED = 42


def load_uploaded_csv(uploaded_file) -> pd.DataFrame | None:
    """Read an uploaded CSV file into a Pandas DataFrame."""
    if uploaded_file is None:
        return None
    return pd.read_csv(uploaded_file)


def show_phase_note(title: str, description: str):
    """Display a phase heading and a short explanation."""
    st.markdown(f"### {title}")
    st.caption(description)


@st.cache_data(show_spinner=False)
def load_fixed_sample_portfolio() -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Load the default fixed synthetic portfolio.

    This function deliberately uses a fixed seed. Therefore, every time
    the app opens, it starts with the same representative SME portfolio.
    That makes it suitable for matching an embedded Power BI dashboard.
    """
    return generate_synthetic_data(
        n_smes=FIXED_SAMPLE_N_SMES,
        days=FIXED_SAMPLE_DAYS,
        seed=FIXED_SAMPLE_SEED,
    )


@st.cache_data(show_spinner=False)
def load_new_synthetic_portfolio(
    n_smes: int,
    days: int,
    seed: int,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Generate a new synthetic portfolio.

    This mode is optional and is useful for demonstration/testing.
    Results may differ from the embedded Power BI dashboard.
    """
    return generate_synthetic_data(
        n_smes=n_smes,
        days=days,
        seed=seed,
    )


st.title("SME Credit Early Warning System")
st.markdown(
    """
A SQL-focused credit risk analytics web application. The app loads SME portfolio data into SQLite,
creates early warning indicators using SQL CTEs, applies anomaly detection, and exports clean files
for later Power BI dashboard development.
"""
)

st.info(
    """
**Portfolio note:** The app loads a fixed synthetic SME portfolio by default so that the
Streamlit results can remain consistent with the Power BI dashboard built from the same sample export.
Users can also generate a new synthetic portfolio or upload their own CSV files.
"""
)

with st.sidebar:
    st.header("Data Input")

    input_mode = st.radio(
        "Choose data source",
        [
            "Use fixed sample portfolio",
            "Generate new synthetic Irish SME data",
            "Upload my own CSV files",
        ],
        help=(
            "The fixed sample portfolio is recommended for recruiter demonstrations because "
            "it can match the Power BI dashboard built from the same exported files."
        ),
    )

    st.divider()

    contamination = st.slider(
        "Expected anomaly share",
        min_value=0.05,
        max_value=0.35,
        value=0.18,
        step=0.01,
        help="Used by Isolation Forest. Higher value flags more SMEs as anomalous.",
    )

    if input_mode == "Use fixed sample portfolio":
        st.success(
            f"Default portfolio: {FIXED_SAMPLE_N_SMES} SMEs, "
            f"{FIXED_SAMPLE_DAYS} days, seed {FIXED_SAMPLE_SEED}."
        )
        run_app = True

    elif input_mode == "Generate new synthetic Irish SME data":
        st.warning(
            "This will create a new portfolio. The results may not match the embedded Power BI dashboard."
        )
        n_smes = st.slider("Number of SMEs", 50, 500, 200, 25)
        days = st.slider("Monitoring period in days", 90, 365, 180, 30)
        seed = st.number_input("Random seed", value=42, step=1)
        run_app = st.button("Generate new data and run EWS", type="primary")

    else:
        st.markdown("Upload three CSV files using the exact expected schemas.")
        sme_file = st.file_uploader("sme_profiles.csv", type=["csv"])
        tx_file = st.file_uploader("transactions.csv", type=["csv"])
        bal_file = st.file_uploader("daily_balances.csv", type=["csv"])
        run_app = st.button("Upload data and run EWS", type="primary")


with st.expander("Expected input schemas", expanded=False):
    st.markdown(
        """
**sme_profiles.csv**
- `sme_id`
- `sector`
- `region`
- `base_monthly_revenue_eur`
- `overdraft_limit_eur`

**transactions.csv**
- `sme_id`
- `tx_date`
- `tx_type`
- `amount_eur`
- `is_returned_direct_debit`

**daily_balances.csv**
- `sme_id`
- `balance_date`
- `end_of_day_balance_eur`
        """
    )


if not run_app:
    st.info("Use the sidebar to generate synthetic data or upload your own CSV files.")
    st.stop()


# -----------------------------
# Phase 1: Data Preparation
# -----------------------------
show_phase_note(
    "Phase 1 — Relational Data Preparation",
    "The app loads a fixed sample portfolio by default, or accepts newly generated/uploaded relational SME data.",
)

if input_mode == "Use fixed sample portfolio":
    sme_profiles, transactions, daily_balances = load_fixed_sample_portfolio()

elif input_mode == "Generate new synthetic Irish SME data":
    sme_profiles, transactions, daily_balances = load_new_synthetic_portfolio(
        n_smes=n_smes,
        days=days,
        seed=int(seed),
    )

else:
    sme_profiles = load_uploaded_csv(sme_file)
    transactions = load_uploaded_csv(tx_file)
    daily_balances = load_uploaded_csv(bal_file)

    if sme_profiles is None or transactions is None or daily_balances is None:
        st.error("Please upload all three required CSV files.")
        st.stop()


validation_errors = validate_input_tables(sme_profiles, transactions, daily_balances)
if validation_errors:
    st.error("Uploaded data has schema issues:")
    for error in validation_errors:
        st.write(f"- {error}")
    st.stop()


col1, col2, col3 = st.columns(3)
col1.metric("SMEs", f"{sme_profiles['sme_id'].nunique():,}")
col2.metric("Transactions", f"{len(transactions):,}")
col3.metric("Daily balance rows", f"{len(daily_balances):,}")


# -----------------------------
# Phase 2: SQLite Build
# -----------------------------
show_phase_note(
    "Phase 2 — SQLite Database Creation",
    "All tables are loaded into SQLite before feature engineering. This keeps SQL at the centre of the workflow instead of doing everything directly in Pandas.",
)

with tempfile.TemporaryDirectory() as tmpdir:
    db_path = os.path.join(tmpdir, "sme_ews.db")
    conn = create_sqlite_database(db_path, sme_profiles, transactions, daily_balances)

    db_tables = pd.read_sql_query(
        "SELECT name FROM sqlite_master WHERE type='table' ORDER BY name;",
        conn,
    )
    st.write("SQLite tables created:", ", ".join(db_tables["name"].tolist()))

    # -----------------------------
    # Phase 3: SQL Feature Engineering
    # -----------------------------
    show_phase_note(
        "Phase 3 — SQL Feature Engineering with CTEs",
        "Early warning indicators are produced using SQL CTE chains: revenue deterioration, overdraft strain, returned direct debit severity, and balance volatility.",
    )

    with st.expander("Read the SQL feature engineering concept note", expanded=False):
        st.code(get_feature_sql_text(), language="text")

    features = build_features_with_sql(conn)
    st.dataframe(features.head(20), use_container_width=True)

    # -----------------------------
    # Phase 4: ML Risk Scoring
    # -----------------------------
    show_phase_note(
        "Phase 4 — Isolation Forest Risk Scoring",
        "The SQL-generated features are passed into an unsupervised anomaly detection model to identify SMEs requiring analyst review.",
    )

    ews_scores = score_smes(features, contamination=contamination)
    ews_scores["analyst_explanation"] = ews_scores.apply(create_explanation, axis=1)

    risk_counts = (
        ews_scores["risk_tier"]
        .value_counts()
        .reindex(RISK_ORDER)
        .fillna(0)
        .astype(int)
    )

    c1, c2, c3, c4 = st.columns(4)
    c1.metric("Critical", int(risk_counts["Critical"]))
    c2.metric("Elevated Concern", int(risk_counts["Elevated Concern"]))
    c3.metric("Watchlist", int(risk_counts["Watchlist"]))
    c4.metric("Normal", int(risk_counts["Normal"]))

    chart_data = (
        ews_scores.groupby(["sector", "risk_tier"])
        .size()
        .reset_index(name="sme_count")
    )

    fig = px.bar(
        chart_data,
        x="sector",
        y="sme_count",
        color="risk_tier",
        category_orders={"risk_tier": RISK_ORDER},
        title="Risk Tier by Sector",
    )
    st.plotly_chart(fig, use_container_width=True)

    st.markdown("### Highest-risk SMEs")
    display_cols = [
        "sme_id",
        "sector",
        "region",
        "risk_tier",
        "anomaly_score",
        "primary_risk_driver",
        "primary_driver_pct",
        "analyst_explanation",
        "revenue_drop_pct",
        "overdraft_strain_days_60d",
        "returned_dd_count_90d",
        "balance_volatility_ratio_30d",
    ]
    st.dataframe(ews_scores[display_cols].head(30), use_container_width=True)

    st.markdown("### SME Deep Dive")
    selected_sme = st.selectbox("Select SME", ews_scores["sme_id"].tolist())
    selected_score = ews_scores.loc[ews_scores["sme_id"] == selected_sme].iloc[0]
    selected_balances = daily_balances[daily_balances["sme_id"] == selected_sme].copy()
    selected_transactions = transactions[transactions["sme_id"] == selected_sme].copy()

    d1, d2, d3, d4 = st.columns(4)
    d1.metric("Risk tier", selected_score["risk_tier"])
    d2.metric("Anomaly score", f"{selected_score['anomaly_score']:.4f}")
    d3.metric("Primary driver", selected_score["primary_risk_driver"])
    d4.metric("Driver contribution", f"{selected_score['primary_driver_pct']:.0f}%")

    balance_fig = px.line(
        selected_balances,
        x="balance_date",
        y="end_of_day_balance_eur",
        title=f"End-of-day Balance Trend — {selected_sme}",
    )
    st.plotly_chart(balance_fig, use_container_width=True)

    returned_tx = selected_transactions[
        selected_transactions["is_returned_direct_debit"] == 1
    ]

    if not returned_tx.empty:
        returned_fig = px.bar(
            returned_tx,
            x="tx_date",
            y="amount_eur",
            title=f"Returned Direct Debits — {selected_sme}",
        )
        st.plotly_chart(returned_fig, use_container_width=True)
    else:
        st.caption("No returned direct debits found for this SME in the available data.")

    # -----------------------------
    # Phase 5: Export Outputs
    # -----------------------------
    show_phase_note(
        "Phase 5 — Export Files for Power BI",
        "The app exports four clean CSV outputs. For a consistent Power BI dashboard, build the dashboard from the fixed sample portfolio export.",
    )

    transactions_last_90 = transactions.copy()
    transactions_last_90["tx_date"] = pd.to_datetime(transactions_last_90["tx_date"])
    max_tx_date = transactions_last_90["tx_date"].max()
    transactions_last_90 = transactions_last_90[
        transactions_last_90["tx_date"] > max_tx_date - pd.Timedelta(days=90)
    ]
    transactions_last_90["tx_date"] = transactions_last_90["tx_date"].dt.date.astype(str)

    export_files = {
        "ews_scores.csv": ews_scores,
        "sme_profiles.csv": sme_profiles,
        "daily_balances.csv": daily_balances,
        "transactions_last_90_days.csv": transactions_last_90,
    }

    zip_bytes = build_export_zip(export_files)

    if input_mode == "Use fixed sample portfolio":
        st.success(
            "This export is the recommended fixed sample dataset for building the Power BI dashboard."
        )
    else:
        st.warning(
            "This export is based on a non-default dataset. It may not match the embedded Power BI dashboard."
        )

    st.download_button(
        label="Download all Power BI-ready CSV files as ZIP",
        data=zip_bytes,
        file_name="sme_credit_ews_outputs.zip",
        mime="application/zip",
        type="primary",
    )

    st.download_button(
        label="Download scored SME file only",
        data=dataframe_to_csv_bytes(ews_scores),
        file_name="ews_scores.csv",
        mime="text/csv",
    )

    # -----------------------------
    # Phase 6: Optional Power BI Embed
    # -----------------------------
    show_phase_note(
        "Phase 6 — Power BI Dashboard",
        "After building and publishing the Power BI dashboard from the fixed sample export, paste the public embed URL into the code below.",
    )

    st.info(
        """
Power BI dashboard embed is not active yet. After publishing your report,
replace `POWER_BI_EMBED_URL` in `app.py` with your Power BI public embed URL.
"""
    )

    # To activate Power BI embedding later:
    #
    # import streamlit.components.v1 as components
    #
    # POWER_BI_EMBED_URL = "PASTE_YOUR_POWER_BI_EMBED_URL_HERE"
    #
    # components.html(
    #     f"""
    #     <iframe title="SME Credit Early Warning Dashboard"
    #     width="100%"
    #     height="650"
    #     src="{POWER_BI_EMBED_URL}"
    #     frameborder="0"
    #     allowFullScreen="true">
    #     </iframe>
    #     """,
    #     height=700,
    # )

    conn.close()
