"""
Phase 1 — Synthetic SME Data Generation
Creates realistic Irish SME portfolio data across three relational tables:
1. sme_profiles
2. transactions
3. daily_balances
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from datetime import datetime, timedelta

SECTORS = ["Retail", "Hospitality", "Construction", "Professional Services", "Food & Beverage"]
REGIONS = ["Dublin", "Munster", "Connacht", "Ulster"]
DISTRESS_ARCHETYPES = ["Healthy", "Slow bleed", "Liquidity crunch", "Seasonal trap"]


def _month_factor(sector: str, month: int) -> float:
    """Seasonal revenue multipliers by sector, with Hospitality showing Irish-style seasonality."""
    if sector == "Hospitality":
        if month in [1, 2]:
            return 0.65
        if month in [7, 8]:
            return 1.45
        if month in [11, 12]:
            return 1.15
        return 1.0
    if sector == "Retail":
        if month == 12:
            return 1.35
        if month in [1, 2]:
            return 0.85
    if sector == "Construction":
        if month in [12, 1]:
            return 0.8
        if month in [5, 6, 7, 8, 9]:
            return 1.15
    return 1.0


def generate_synthetic_data(
    n_smes: int = 200,
    days: int = 180,
    seed: int = 42,
    end_date: str | None = None,
) -> tuple[pd.DataFrame, pd.DataFrame, pd.DataFrame]:
    """
    Generate SME profiles, daily balances, and transaction-level data.

    The output is deliberately relational so the project can demonstrate SQL skills.
    """
    rng = np.random.default_rng(seed)
    if end_date is None:
        end = pd.Timestamp(datetime.today().date())
    else:
        end = pd.Timestamp(end_date)
    dates = pd.date_range(end=end, periods=days, freq="D")

    sme_rows = []
    tx_rows = []
    balance_rows = []

    for i in range(1, n_smes + 1):
        sme_id = f"SME_{i:03d}"
        sector = rng.choice(SECTORS)
        region = rng.choice(REGIONS, p=[0.42, 0.28, 0.16, 0.14])
        base_monthly_revenue_eur = float(np.clip(rng.normal(65000, 22000), 18000, 180000))
        overdraft_limit_eur = float(np.clip(rng.normal(25000, 10000), 5000, 70000))
        opening_balance_eur = float(np.clip(rng.normal(18000, 12000), -5000, 65000))

        # About 22% of the book is stressed, split across three realistic archetypes.
        archetype = rng.choice(
            DISTRESS_ARCHETYPES,
            p=[0.78, 0.08, 0.08, 0.06],
        )
        if archetype == "Seasonal trap" and sector != "Hospitality":
            archetype = "Healthy"

        sme_rows.append(
            {
                "sme_id": sme_id,
                "sector": sector,
                "region": region,
                "base_monthly_revenue_eur": round(base_monthly_revenue_eur, 2),
                "overdraft_limit_eur": round(overdraft_limit_eur, 2),
                "distress_archetype": archetype,
            }
        )

        balance = opening_balance_eur
        for day_no, date in enumerate(dates):
            month_factor = _month_factor(sector, int(date.month))
            daily_revenue_mean = base_monthly_revenue_eur / 30.0 * month_factor
            expense_mean = daily_revenue_mean * rng.normal(0.82, 0.08)

            # Distress behaviour injected into the final monitoring period.
            days_from_end = (dates[-1] - date).days
            if archetype == "Slow bleed":
                # Revenue erosion over six months, still limited direct debit failures.
                erosion = 1 - (day_no / max(days - 1, 1)) * 0.42
                daily_revenue_mean *= erosion
                expense_mean *= 1.03
            elif archetype == "Liquidity crunch" and days_from_end <= 45:
                # Sudden liquidity pressure; high returned debit probability.
                daily_revenue_mean *= 0.58
                expense_mean *= 1.20
            elif archetype == "Seasonal trap" and days_from_end <= 60:
                # Hospitality was strong in summer but weak in winter/recent period.
                daily_revenue_mean *= 0.52
                expense_mean *= 1.05

            credit_amount = float(np.clip(rng.normal(daily_revenue_mean, daily_revenue_mean * 0.28), 0, None))
            debit_amount = float(np.clip(rng.normal(expense_mean, expense_mean * 0.25), 0, None))

            # Occasional larger supplier payments.
            if rng.random() < 0.12:
                debit_amount += float(np.clip(rng.normal(3200, 1100), 500, None))

            returned_prob = 0.004
            if archetype == "Liquidity crunch" and days_from_end <= 45:
                returned_prob = 0.18
            elif archetype == "Seasonal trap" and days_from_end <= 60:
                returned_prob = 0.08
            elif archetype == "Slow bleed" and days_from_end <= 30:
                returned_prob = 0.025

            returned_debit = rng.random() < returned_prob
            returned_amount = float(np.clip(rng.normal(850, 320), 100, 2500)) if returned_debit else 0.0

            balance = balance + credit_amount - debit_amount - returned_amount
            balance_noise = float(rng.normal(0, 450))
            end_of_day_balance_eur = balance + balance_noise

            tx_rows.append(
                {
                    "sme_id": sme_id,
                    "tx_date": date.date().isoformat(),
                    "tx_type": "Credit",
                    "amount_eur": round(credit_amount, 2),
                    "is_returned_direct_debit": 0,
                }
            )
            tx_rows.append(
                {
                    "sme_id": sme_id,
                    "tx_date": date.date().isoformat(),
                    "tx_type": "Debit",
                    "amount_eur": round(debit_amount, 2),
                    "is_returned_direct_debit": 0,
                }
            )
            if returned_debit:
                tx_rows.append(
                    {
                        "sme_id": sme_id,
                        "tx_date": date.date().isoformat(),
                        "tx_type": "Returned Direct Debit",
                        "amount_eur": round(returned_amount, 2),
                        "is_returned_direct_debit": 1,
                    }
                )

            balance_rows.append(
                {
                    "sme_id": sme_id,
                    "balance_date": date.date().isoformat(),
                    "end_of_day_balance_eur": round(end_of_day_balance_eur, 2),
                }
            )

    return pd.DataFrame(sme_rows), pd.DataFrame(tx_rows), pd.DataFrame(balance_rows)
