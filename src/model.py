"""
Phase 4 — Machine Learning Risk Scoring
Uses Isolation Forest for unsupervised early warning detection.
Feature contribution percentages are produced with a transparent proxy method.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.ensemble import IsolationForest
from sklearn.preprocessing import StandardScaler

FEATURE_COLUMNS = [
    "revenue_drop_pct",
    "overdraft_strain_ratio_60d",
    "returned_dd_weighted_score",
    "balance_volatility_ratio_30d",
    "average_balance_30d",
]

RISK_DIRECTION = {
    "revenue_drop_pct": 1,
    "overdraft_strain_ratio_60d": 1,
    "returned_dd_weighted_score": 1,
    "balance_volatility_ratio_30d": 1,
    "average_balance_30d": -1,
}

DISPLAY_NAMES = {
    "revenue_drop_pct": "Revenue drop",
    "overdraft_strain_ratio_60d": "Overdraft strain",
    "returned_dd_weighted_score": "Returned direct debits",
    "balance_volatility_ratio_30d": "Balance volatility",
    "average_balance_30d": "Weak average balance",
}


def assign_risk_tier(anomaly_score: float) -> str:
    """Convert raw anomaly score into an analyst-friendly monitoring tier."""
    if anomaly_score < -0.15:
        return "Critical"
    if anomaly_score < -0.05:
        return "Elevated Concern"
    if anomaly_score < 0:
        return "Watchlist"
    return "Normal"


def _feature_contributions(features: pd.DataFrame) -> pd.DataFrame:
    """
    Transparent contribution proxy.

    This is not SHAP. It explains each risk flag by measuring how far each SME is from
    portfolio average in the risky direction, then normalising contributions to 100%.
    """
    contribution_input = pd.DataFrame(index=features.index)

    for col in FEATURE_COLUMNS:
        series = features[col].astype(float).replace([np.inf, -np.inf], np.nan).fillna(0)
        median = series.median()
        std = series.std(ddof=0)
        if std == 0 or np.isnan(std):
            std = 1
        directional_z = ((series - median) / std) * RISK_DIRECTION[col]
        contribution_input[col] = directional_z.clip(lower=0)

    total = contribution_input.sum(axis=1).replace(0, np.nan)
    contribution_pct = contribution_input.div(total, axis=0).fillna(0) * 100
    contribution_pct = contribution_pct.rename(columns={c: f"contribution_{c}" for c in contribution_pct.columns})
    return contribution_pct.round(2)


def score_smes(features: pd.DataFrame, contamination: float = 0.18, random_state: int = 42) -> pd.DataFrame:
    """Fit Isolation Forest and return scored SMEs with feature contribution breakdown."""
    model_input = features[FEATURE_COLUMNS].copy()
    model_input = model_input.replace([np.inf, -np.inf], np.nan).fillna(0)

    scaler = StandardScaler()
    x_scaled = scaler.fit_transform(model_input)

    clf = IsolationForest(
        n_estimators=250,
        contamination=contamination,
        random_state=random_state,
    )
    clf.fit(x_scaled)

    # sklearn score_samples: lower is more anomalous. Offset makes threshold around zero.
    anomaly_score = clf.decision_function(x_scaled)
    prediction = clf.predict(x_scaled)

    scored = features.copy()
    scored["anomaly_score"] = anomaly_score.round(4)
    scored["is_anomaly"] = (prediction == -1).astype(int)
    scored["risk_tier"] = scored["anomaly_score"].apply(assign_risk_tier)

    contribution_pct = _feature_contributions(features)
    scored = pd.concat([scored, contribution_pct], axis=1)

    contribution_cols = list(contribution_pct.columns)
    top_driver_raw = contribution_pct.idxmax(axis=1).str.replace("contribution_", "", regex=False)
    scored["primary_risk_driver"] = top_driver_raw.map(DISPLAY_NAMES)
    scored["primary_driver_pct"] = contribution_pct.max(axis=1).round(2)

    ordered = scored.sort_values("anomaly_score", ascending=True).reset_index(drop=True)
    return ordered


def create_explanation(row: pd.Series) -> str:
    """Create a short analyst-readable explanation for one SME."""
    pairs = []
    for col in FEATURE_COLUMNS:
        pct = row.get(f"contribution_{col}", 0)
        if pct > 0:
            pairs.append((DISPLAY_NAMES[col], pct))
    pairs = sorted(pairs, key=lambda x: x[1], reverse=True)[:3]
    if not pairs:
        return "No material early warning driver detected."
    return "; ".join([f"{name}: {pct:.0f}%" for name, pct in pairs])
