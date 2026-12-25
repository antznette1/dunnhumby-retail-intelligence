"""Validate candidate keys in the raw retail warehouse."""

from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"


# Candidate keys to investigate.
# These are hypotheses, not enforced database constraints.
CANDIDATE_KEYS = {
    "product": ["PRODUCT_ID"],
    "hh_demographic": ["household_key"],
    "campaign_desc": ["CAMPAIGN"],
    "campaign_table": ["household_key", "CAMPAIGN"],
    "coupon": ["COUPON_UPC", "PRODUCT_ID", "CAMPAIGN"],
    # Preserve distinct promotional attribute combinations.
# This is a revised candidate key, not an enforced constraint.
"causal_data": [
    "PRODUCT_ID",
    "STORE_ID",
    "WEEK_NO",
    "display",
    "mailer",
],
    "coupon_redempt": [
        "household_key", "DAY", "COUPON_UPC", "CAMPAIGN"
    ],
    "transaction_data": ["BASKET_ID", "PRODUCT_ID"],
}


def validate_key(conn, table_name, key_columns):
    """Validate a single-column or composite candidate key."""

    # Normalise each key column without modifying the raw data.
    normalised_columns = ", ".join(
        f"NULLIF(TRIM({column}), '') AS {column}"
        for column in key_columns
    )

    # A composite key is missing if any component is missing.
    missing_condition = " OR ".join(
        f"{column} IS NULL"
        for column in key_columns
    )

    # Represent the key as a tuple, including composite keys.
    key_expression = ", ".join(key_columns)

    query = f"""
        WITH normalised_keys AS (

            SELECT {normalised_columns}
            FROM raw.{table_name}

        ),

        key_metrics AS (

            SELECT
                COUNT(*) AS total_records,

                COUNT(*) FILTER (
                    WHERE {missing_condition}
                ) AS missing_keys,

                COUNT(DISTINCT ({key_expression})) FILTER (
                    WHERE NOT ({missing_condition})
                ) AS distinct_keys

            FROM normalised_keys

        )

        SELECT
            total_records,
            distinct_keys,
            missing_keys,

            total_records - missing_keys - distinct_keys
                AS duplicate_records,

            CASE
                WHEN total_records = distinct_keys
                    THEN 'PASS'
                ELSE 'FAIL'
            END AS validation_status

        FROM key_metrics
    """

    print(f"\nTable: raw.{table_name}")
    print(f"Candidate key: {key_expression}")

    conn.sql(query).show()


def validate_all_keys():
    """Run candidate key validation across all source tables."""

    with duckdb.connect(str(DB_PATH), read_only=True) as conn:

        for table_name, key_columns in CANDIDATE_KEYS.items():
            validate_key(conn, table_name, key_columns)


if __name__ == "__main__":
    validate_all_keys()