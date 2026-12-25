"""Build and validate the retail analytical data model."""

import json
from decimal import Decimal
from pathlib import Path

import duckdb


# Project configuration.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = (
    PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"
)

SQL_PATH = PROJECT_ROOT / "sql" / "build_models.sql"

BASELINE_PATH = (
    PROJECT_ROOT / "config" / "historical_baseline.json"
)


def validate_models(conn, baseline: dict) -> None:
    """Validate analytical model counts and financial totals."""

    staging_counts = baseline["expected_staging_record_counts"]

    # Expected counts established during staging validation.
    expected_counts = {
        "dim_product": staging_counts["stg_product"],
        "dim_study_day": baseline["study_calendar"]["total_days"],
        "dim_study_week": baseline["study_calendar"]["total_weeks"],
        "dim_campaign": staging_counts["stg_campaign_desc"],
        "dim_display": 10,
        "dim_mailer": 11,
        "fact_transaction": staging_counts["stg_transaction_data"],
        "fact_coupon_redemption": staging_counts["stg_coupon_redempt"],
        "fact_campaign_participation": staging_counts["stg_campaign_table"],
        "fact_promotion_configuration": staging_counts["stg_causal_data"],
        "bridge_coupon_product": staging_counts["stg_coupon"],
        "mart_household_campaign": staging_counts["stg_campaign_table"],
        "mart_campaign_coverage": staging_counts["stg_campaign_desc"],
    }

    # Calculate expected counts for dimensions built
    # from multiple source tables or composite identifiers.
    expected_counts["dim_household"] = conn.execute(
        """
        SELECT COUNT(*)
        FROM (
            SELECT household_key
            FROM staging.stg_transaction_data

            UNION

            SELECT household_key
            FROM staging.stg_campaign_table

            UNION

            SELECT household_key
            FROM staging.stg_coupon_redempt

            UNION

            SELECT household_key
            FROM staging.stg_hh_demographic
        ) households
        """
    ).fetchone()[0]

    expected_counts["dim_store"] = conn.execute(
        """
        SELECT COUNT(*)
        FROM (
            SELECT store_id
            FROM staging.stg_transaction_data

            UNION

            SELECT store_id
            FROM staging.stg_causal_data
        ) stores
        """
    ).fetchone()[0]

    expected_counts["dim_coupon_campaign"] = conn.execute(
        """
        SELECT COUNT(DISTINCT (coupon_upc, campaign_id))
        FROM staging.stg_coupon
        """
    ).fetchone()[0]

    expected_counts[
        "agg_product_store_week_promotion"
    ] = conn.execute(
        """
        SELECT COUNT(DISTINCT (
            product_id,
            store_id,
            study_week
        ))
        FROM staging.stg_causal_data
        """
    ).fetchone()[0]

    print("\nANALYTICAL MODEL RECORD COUNTS")
    print("-" * 100)

    for table_name, expected_count in expected_counts.items():

        actual_count = conn.execute(
            f"SELECT COUNT(*) FROM mart.{table_name}"
        ).fetchone()[0]

        passed = actual_count == expected_count
        status = "PASS" if passed else "FAIL"

        print(
            f"{table_name:<40} "
            f"Expected: {expected_count:>12,} "
            f"Actual: {actual_count:>12,} "
            f"{status}"
        )

        if not passed:
            raise ValueError(
                f"Record count mismatch: {table_name}"
            )

    # Reconcile transaction financial measures.
    result = conn.execute(
        """
        SELECT
            SUM(quantity) AS total_quantity,
            SUM(sales_value) AS total_sales_value,
            SUM(retail_disc) AS total_retail_discount,
            SUM(coupon_disc) AS total_coupon_discount,
            SUM(coupon_match_disc)
                AS total_coupon_match_discount,
            SUM(customer_expenditure)
                AS total_customer_expenditure

        FROM mart.fact_transaction
        """
    )

    column_names = [
        column[0] for column in result.description
    ]

    actual_totals = dict(
        zip(column_names, result.fetchone())
    )

    print("\nFINANCIAL AND QUANTITY RECONCILIATION")
    print("-" * 100)

    for metric, actual_value in actual_totals.items():

        expected_value = Decimal(
            str(baseline["transaction_control_totals"][metric])
        )

        passed = actual_value == expected_value
        status = "PASS" if passed else "FAIL"

        print(
            f"{metric:<35} "
            f"Expected: {expected_value:>15,} "
            f"Actual: {actual_value:>15,} "
            f"{status}"
        )

        if not passed:
            raise ValueError(
                f"Control total mismatch: {metric}"
            )

    # Confirm that campaign aggregation preserves
    # the original number of coupon redemptions.
    redemption_count = conn.execute(
        """
        SELECT SUM(redemption_count)
        FROM mart.mart_household_campaign
        """
    ).fetchone()[0]

    expected_redemptions = staging_counts[
        "stg_coupon_redempt"
    ]

    print("\nCAMPAIGN REDEMPTION RECONCILIATION")
    print("-" * 100)

    if redemption_count != expected_redemptions:
        raise ValueError(
            "Campaign aggregation changed redemption totals."
        )

    print(
        f"Expected: {expected_redemptions:,} "
        f"Actual: {redemption_count:,} PASS"
    )


def build_models() -> None:
    """Build and validate all analytical model objects."""

    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"Warehouse not found: {DATABASE_PATH}"
        )

    baseline = json.loads(
        BASELINE_PATH.read_text(encoding="utf-8")
    )

    model_sql = SQL_PATH.read_text(encoding="utf-8")

    print("Building analytical data model...")

    with duckdb.connect(str(DATABASE_PATH)) as conn:

        conn.execute("BEGIN TRANSACTION")

        try:
            # Execute all model definitions.
            conn.execute(model_sql)

            # Validate before publishing the models.
            validate_models(conn, baseline)

            conn.execute("COMMIT")

        except Exception:
            conn.execute("ROLLBACK")

            print("\nAnalytical model build failed.")
            print("All model changes have been rolled back.")

            raise

    print("\nAnalytical data model built successfully.")


if __name__ == "__main__":
    build_models()