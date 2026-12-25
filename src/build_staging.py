"""Build and validate the staging layer."""

import json
from decimal import Decimal
from pathlib import Path

import duckdb


# Resolve project paths independently of the working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = (
    PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"
)

SQL_PATH = PROJECT_ROOT / "sql" / "build_staging.sql"

BASELINE_PATH = (
    PROJECT_ROOT / "config" / "historical_baseline.json"
)


def validate_record_counts(conn, baseline: dict) -> None:
    """Compare staging record counts against the baseline."""

    expected_counts = baseline["expected_staging_record_counts"]

    print("\nSTAGING RECORD COUNT VALIDATION")
    print("-" * 75)

    for table_name, expected_count in expected_counts.items():

        # Quote the identifier safely before constructing SQL.
        identifier = '"' + table_name.replace('"', '""') + '"'

        actual_count = conn.execute(
            f"SELECT COUNT(*) FROM staging.{identifier}"
        ).fetchone()[0]

        passed = actual_count == expected_count

        status = "PASS" if passed else "FAIL"

        print(
            f"{table_name:<25} "
            f"Expected: {expected_count:>12,} "
            f"Actual: {actual_count:>12,} "
            f"{status}"
        )

        if not passed:
            raise ValueError(
                f"Record count mismatch for {table_name}"
            )


def validate_control_totals(conn, baseline: dict) -> None:
    """Reconcile transaction metrics against the raw baseline."""

    expected_totals = baseline["transaction_control_totals"]

    result = conn.execute(
        """
        SELECT
            COUNT(*) AS total_records,

            COUNT(DISTINCT basket_id) AS total_baskets,

            COUNT(DISTINCT household_key) AS total_households,

            COUNT(DISTINCT product_id) AS distinct_products,

            COUNT(DISTINCT store_id) AS distinct_stores,

            SUM(quantity) AS total_quantity,

            SUM(sales_value) AS total_sales_value,

            SUM(retail_disc) AS total_retail_discount,

            SUM(coupon_disc) AS total_coupon_discount,

            SUM(coupon_match_disc)
                AS total_coupon_match_discount,

            SUM(sales_value + coupon_disc)
                AS total_customer_expenditure

        FROM staging.stg_transaction_data
        """
    )

    # Convert the SQL result into a named dictionary.
    column_names = [
        column[0] for column in result.description
    ]

    actual_totals = dict(
        zip(column_names, result.fetchone())
    )

    print("\nTRANSACTION CONTROL TOTAL VALIDATION")
    print("-" * 85)

    for metric, expected_value in expected_totals.items():

        # Monetary baseline values are stored as strings
        # to avoid floating-point precision issues.
        if isinstance(expected_value, str):
            expected_value = Decimal(expected_value)

        actual_value = actual_totals[metric]

        passed = actual_value == expected_value

        status = "PASS" if passed else "FAIL"

        print(
            f"{metric:<30} "
            f"Expected: {expected_value:>15,} "
            f"Actual: {actual_value:>15,} "
            f"{status}"
        )

        if not passed:
            raise ValueError(
                f"Control total mismatch for {metric}"
            )


def build_staging() -> None:
    """Build staging tables and validate before committing."""

    # Prevent accidental creation of an empty warehouse.
    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"Warehouse not found: {DATABASE_PATH}"
        )

    # Load the historical validation baseline.
    baseline = json.loads(
        BASELINE_PATH.read_text(encoding="utf-8")
    )

    # Load the staging transformation SQL.
    staging_sql = SQL_PATH.read_text(encoding="utf-8")

    print("Building staging layer...")

    with duckdb.connect(str(DATABASE_PATH)) as conn:

        conn.execute("BEGIN TRANSACTION")

        try:
            # Build all eight staging tables.
            conn.execute(staging_sql)

            # Validate record counts.
            validate_record_counts(conn, baseline)

            # Validate transaction control totals.
            validate_control_totals(conn, baseline)

            # Publish the staging tables only after validation.
            conn.execute("COMMIT")

        except Exception:
            conn.execute("ROLLBACK")

            print("\nStaging build failed.")
            print("All staging changes have been rolled back.")

            raise

    print("\nStaging layer built successfully.")


if __name__ == "__main__":
    build_staging()