"""Statistical and commercial diagnostics for retail revenue."""

import math

import duckdb
import numpy as np
import pandas as pd

from src.semantic_engine import SemanticEngine


engine = SemanticEngine()

# Reuse governed metric definitions rather than duplicating formulas.
WEEKLY_METRICS = {
    "revenue": "retailer_revenue",
    "active_households": "active_households",
    "baskets": "total_baskets",
    "baskets_per_household": "baskets_per_household",
    "average_basket_revenue": "average_basket_revenue",
}

calendar = engine.business_registry["study_calendar"]
window = calendar["comparable_weekly_window"]


def query(sql, params=None):
    """Execute a trusted analytical query against the warehouse."""

    with duckdb.connect(
        str(engine.database_path),
        read_only=True,
        config={"enable_external_access": "false"},
    ) as conn:
        return conn.execute(sql, params or []).df()


def validate_week(week):
    """Reject weeks outside the observed study calendar."""

    if type(week) is not int or not (
        calendar["first_week"] <= week <= calendar["last_week"]
    ):
        raise ValueError(f"Invalid study week: {week}")


def get_weekly_metrics(start_week=1, end_week=102):
    """Retrieve weekly KPIs using governed metric expressions."""

    validate_week(start_week)
    validate_week(end_week)

    if start_week > end_week:
        raise ValueError("Start week must not exceed end week.")

    expressions = ",\n".join(
        f"{engine.metrics[metric]['expression']} AS {alias}"
        for alias, metric in WEEKLY_METRICS.items()
    )

    return query(
        f"""
        WITH weekly AS (
            SELECT study_week, {expressions}
            FROM mart.fact_transaction
            WHERE study_week BETWEEN ? AND ?
            GROUP BY study_week
        )
        SELECT weekly.*, w.observed_days, w.is_partial_week
        FROM weekly
        JOIN mart.dim_study_week w USING (study_week)
        ORDER BY study_week
        """,
        [start_week, end_week],
    )


def detect_revenue_anomalies(threshold=3.5):
    """Detect historical anomalies using the modified Z-score."""

    if not math.isfinite(threshold) or threshold <= 0:
        raise ValueError("Threshold must be positive and finite.")

    weekly = get_weekly_metrics(
        window["start_week"], window["end_week"]
    )

    weekly = weekly.loc[~weekly["is_partial_week"]].copy()

    revenue = weekly["revenue"]
    median = float(revenue.median())
    mad = float((revenue - median).abs().median())

    # A zero MAD makes the modified Z-score undefined.
    if mad == 0 or not math.isfinite(mad):
        raise ValueError("Cannot calculate anomalies with this MAD.")

    weekly["modified_z_score"] = (
        0.67448975 * (revenue - median) / mad
    )

    anomalies = weekly.loc[
        weekly["modified_z_score"].abs() > threshold
    ]

    return {
        "method": "Modified Z-score",
        "baseline_start_week": window["start_week"],
        "baseline_end_week": window["end_week"],
        "median_revenue": median,
        "mad": mad,
        "threshold": threshold,
        "anomalies": anomalies.to_dict("records"),
        "limitation": (
            "Retrospective baseline; anomalies do not establish causes."
        ),
    }


def comparison_weeks(baseline_week, target_week):
    """Retrieve two comparable, fully observed weeks."""

    validate_week(baseline_week)
    validate_week(target_week)

    if baseline_week >= target_week:
        raise ValueError("Target week must follow baseline week.")

    weekly = get_weekly_metrics(baseline_week, target_week)

    selected = weekly.loc[
        weekly["study_week"].isin([baseline_week, target_week])
    ]

    if len(selected) != 2 or selected["is_partial_week"].any():
        raise ValueError("Two fully observed weeks are required.")

    return selected.set_index("study_week")


def decompose_revenue_change(baseline_week, target_week):
    """Attribute revenue movement using additive LMDI."""

    weekly = comparison_weeks(baseline_week, target_week)

    baseline = weekly.loc[baseline_week]
    target = weekly.loc[target_week]

    r0, r1 = float(baseline["revenue"]), float(target["revenue"])

    drivers = {
        "active_households": "active_households",
        "shopping_frequency": "baskets_per_household",
        "mean_basket_revenue": "average_basket_revenue",
    }

    # Logarithmic decomposition requires positive inputs.
    values = [r0, r1] + [
        float(row[column])
        for row in (baseline, target)
        for column in drivers.values()
    ]

    if any(not math.isfinite(v) or v <= 0 for v in values):
        raise ValueError("LMDI requires positive, finite inputs.")

    change = r1 - r0

    logarithmic_mean = (
        r0 if r0 == r1
        else change / np.log1p(change / r0)
    )

    contributions = {
        name: float(
            logarithmic_mean
            * np.log(target[column] / baseline[column])
        )
        for name, column in drivers.items()
    }

    residual = change - sum(contributions.values())

    if not math.isclose(residual, 0, abs_tol=0.01):
        raise ValueError("Revenue decomposition failed to reconcile.")

    return {
        "method": "Additive LMDI",
        "baseline_week": baseline_week,
        "target_week": target_week,
        "baseline_revenue": r0,
        "target_revenue": r1,
        "revenue_change": change,
        "growth_pct": 100 * change / r0,
        "contributions": contributions,
        "contribution_pct": {
            name: 100 * value / change if change else None
            for name, value in contributions.items()
        },
        "residual": residual,
        "observation_ramp_up_warning": (
            baseline_week < window["start_week"]
        ),
        "limitation": "Mathematical contributions, not causal effects.",
    }


def analyse_department_contributions(baseline_week, target_week, limit=None):
    """Identify departments contributing to revenue movement."""

    weekly = comparison_weeks(baseline_week, target_week)

    baseline = weekly.loc[baseline_week]
    target = weekly.loc[target_week]
    r0, r1 = float(baseline["revenue"]), float(target["revenue"])
    actual_change = r1 - r0

    if limit is not None and (type(limit) is not int or not 1 <= limit <= 120):
        raise ValueError("Department limit must be an integer from 1 to 120.")

    departments = query(
        """
        WITH department_revenue AS (
            SELECT
                COALESCE(p.department, 'Unknown') AS department,
                SUM(CASE WHEN t.study_week = ?
                    THEN t.sales_value ELSE 0 END) AS baseline_revenue,
                SUM(CASE WHEN t.study_week = ?
                    THEN t.sales_value ELSE 0 END) AS target_revenue
            FROM mart.fact_transaction t
            LEFT JOIN mart.dim_product p
                ON t.product_id = p.product_id
            WHERE t.study_week IN (?, ?)
            GROUP BY 1
        )
        SELECT *,
            target_revenue - baseline_revenue AS revenue_change,
            100.0 * (target_revenue - baseline_revenue)
                / NULLIF(baseline_revenue, 0) AS growth_pct
        FROM department_revenue
        ORDER BY revenue_change DESC
        """,
        [baseline_week, target_week, baseline_week, target_week],
    )

    if not math.isclose(
        float(departments["revenue_change"].sum()),
        actual_change,
        abs_tol=0.01,
        rel_tol=0,
    ):
        raise ValueError("Department contributions failed to reconcile.")

    departments["contribution_pct"] = (
        100 * departments["revenue_change"] / actual_change
        if actual_change else None
    )

    selected = departments if limit is None else departments.head(limit)
    fields = ("active_households", "baskets", "average_basket_revenue")

    return {
        "baseline_week": baseline_week,
        "target_week": target_week,
        "baseline_revenue": r0,
        "target_revenue": r1,
        "revenue_change": actual_change,
        "growth_pct": 100 * actual_change / r0 if r0 else None,
        "baseline_metrics": {field: float(baseline[field]) for field in fields},
        "target_metrics": {field: float(target[field]) for field in fields},
        "total_departments": len(departments),
        "omitted_revenue_change": float(departments.iloc[len(selected):]["revenue_change"].sum()),
        "departments": selected.astype(object).where(
            pd.notna(selected), None
        ).to_dict("records"),
        "observation_ramp_up_warning": (
            baseline_week < window["start_week"]
        ),
        "limitation": (
            "Department contributions describe the same revenue "
            "movement as LMDI and must not be added to it."
        ),
    }


if __name__ == "__main__":
    from pprint import pprint

    print("\nWEEKLY PERFORMANCE")
    print(get_weekly_metrics(91, 92).to_string(index=False))

    print("\nREVENUE ANOMALIES")
    pprint(detect_revenue_anomalies())

    print("\nREVENUE DECOMPOSITION")
    pprint(decompose_revenue_change(91, 92))

    print("\nTOP FIVE DEPARTMENT CONTRIBUTIONS")
    result = analyse_department_contributions(91, 92)
    pprint(result["departments"][:5])