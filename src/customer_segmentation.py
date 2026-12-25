"""Household segmentation using historical purchasing behaviour."""

import numpy as np
import pandas as pd

from sklearn.cluster import KMeans
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import FunctionTransformer, StandardScaler

from src.revenue_diagnostics import query

START_WEEK = 19
END_WEEK = 101
RFM_FEATURES = ["recency", "frequency", "monetary"]


def get_household_features():
    """Retrieve RFM features for the eligible household population."""

    return query("""
        WITH bounds AS (
            SELECT MIN(study_day) AS start_day,
                   MAX(study_day) AS end_day
            FROM mart.dim_study_day
            WHERE study_week BETWEEN ? AND ?
        ),
        eligible AS (
            SELECT DISTINCT household_key
            FROM mart.fact_transaction, bounds
            WHERE study_day < start_day
        )
        SELECT
            e.household_key,
            b.end_day - MAX(t.study_day) AS recency,
            COUNT(DISTINCT t.basket_id) AS frequency,
            COALESCE(SUM(t.sales_value), 0) AS monetary,
            SUM(t.sales_value)
                / NULLIF(COUNT(DISTINCT t.basket_id), 0)
                AS average_basket_revenue
        FROM eligible e
        CROSS JOIN bounds b
        LEFT JOIN mart.fact_transaction t
            ON e.household_key = t.household_key
            AND t.study_day BETWEEN b.start_day AND b.end_day
        GROUP BY e.household_key, b.end_day
        ORDER BY e.household_key
    """, [START_WEEK, END_WEEK])


def segment_households(features):
    """Assign descriptive segments using the validated RFM pipeline."""

    active = features.loc[features["frequency"].gt(0)].copy()
    inactive = features.loc[features["frequency"].eq(0)].copy()

    model = make_pipeline(
        FunctionTransformer(np.log1p),
        StandardScaler(),
        KMeans(n_clusters=4, random_state=42, n_init=20),
    )

    active["cluster"] = model.fit_predict(
        active[RFM_FEATURES].astype(float)
    )

    # Assign names using cluster characteristics, not arbitrary IDs.
    profiles = active.groupby("cluster")[RFM_FEATURES].median()

    high = profiles["monetary"].idxmax()
    low = profiles["monetary"].idxmin()

    remaining = profiles.drop(index=[high, low])
    recent = remaining["recency"].idxmin()
    less_recent = remaining["recency"].idxmax()

    names = {
        high: "High-value frequent shoppers",
        low: "Low-engagement shoppers",
        recent: "Recent moderate shoppers",
        less_recent: "Less-recent moderate shoppers",
    }

    active["segment"] = active["cluster"].map(names)
    inactive["segment"] = "No observed purchases"

    return pd.concat([active, inactive], ignore_index=True)


def get_segment_profiles():
    """Return aggregated commercial profiles for the AI agent."""

    segmented = segment_households(get_household_features())

    profiles = segmented.groupby("segment").agg(
        households=("household_key", "count"),
        median_recency=("recency", "median"),
        median_frequency=("frequency", "median"),
        median_revenue=("monetary", "median"),
        median_basket_revenue=("average_basket_revenue", "median"),
        total_revenue=("monetary", "sum"),
    )

    profiles["household_pct"] = (
        profiles["households"] / len(segmented) * 100
    )
    profiles["revenue_pct"] = (
        profiles["total_revenue"] / segmented["monetary"].sum() * 100
    )

    return profiles.sort_values(
        "total_revenue", ascending=False
    ).round(2).reset_index()