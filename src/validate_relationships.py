"""Validate relationships between raw warehouse tables."""

from pathlib import Path

import duckdb


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"


# Each relationship defines:
# source table, reference table, join columns, mandatory flag.
RELATIONSHIPS = [
    ("transaction_data", "product", ["PRODUCT_ID"], True),
    ("causal_data", "product", ["PRODUCT_ID"], True),
    ("coupon", "product", ["PRODUCT_ID"], True),

    ("campaign_table", "campaign_desc", ["CAMPAIGN"], True),
    ("coupon", "campaign_desc", ["CAMPAIGN"], True),
    ("coupon_redempt", "campaign_desc", ["CAMPAIGN"], True),

    (
        "coupon_redempt",
        "campaign_table",
        ["household_key", "CAMPAIGN"],
        True,
    ),
    (
        "coupon_redempt",
        "coupon",
        ["COUPON_UPC", "CAMPAIGN"],
        True,
    ),

    (
        "transaction_data",
        "hh_demographic",
        ["household_key"],
        False,
    ),
    (
        "campaign_table",
        "hh_demographic",
        ["household_key"],
        False,
    ),
]


def validate_relationship(
    conn,
    source_table,
    reference_table,
    key_columns,
    mandatory,
):
    """Measure reference coverage without multiplying source rows."""

    # Standardise identifiers consistently across both tables.
    normalised_columns = ", ".join(
        f"NULLIF(TRIM({column}), '') AS {column}"
        for column in key_columns
    )

    # A key is incomplete if any component is missing.
    missing_condition = " OR ".join(
        f"s.{column} IS NULL"
        for column in key_columns
    )

    # Generate the join condition for single or composite keys.
    join_condition = " AND ".join(
        f"s.{column} = r.{column}"
        for column in key_columns
    )

    # Optional relationships report coverage rather than failure.
    status_expression = (
        """
        CASE
            WHEN missing_keys = 0
             AND unmatched_records = 0
                THEN 'PASS'
            ELSE 'FAIL'
        END
        """
        if mandatory
        else "'COVERAGE'"
    )

    query = f"""
        WITH source_keys AS (

            SELECT {normalised_columns}
            FROM raw.{source_table}

        ),

        reference_keys AS (

            SELECT {normalised_columns}
            FROM raw.{reference_table}

        ),

        classified_records AS (

            SELECT
                CASE
                    WHEN {missing_condition}
                        THEN 'MISSING'

                    WHEN EXISTS (
                        SELECT 1
                        FROM reference_keys AS r
                        WHERE {join_condition}
                    )
                        THEN 'MATCHED'

                    ELSE 'UNMATCHED'

                END AS match_status

            FROM source_keys AS s

        ),

        relationship_metrics AS (

            SELECT
                COUNT(*) AS total_records,

                COUNT(*) FILTER (
                    WHERE match_status = 'MISSING'
                ) AS missing_keys,

                COUNT(*) FILTER (
                    WHERE match_status = 'MATCHED'
                ) AS matched_records,

                COUNT(*) FILTER (
                    WHERE match_status = 'UNMATCHED'
                ) AS unmatched_records

            FROM classified_records

        )

        SELECT
            total_records,
            missing_keys,
            matched_records,
            unmatched_records,

            ROUND(
                100.0 * matched_records
                / NULLIF(total_records, 0),
                4
            ) AS match_rate_pct,

            {status_expression} AS validation_status

        FROM relationship_metrics
    """

    print(f"\nRelationship: {source_table} -> {reference_table}")
    print(f"Join columns: {', '.join(key_columns)}")
    print(f"Mandatory: {mandatory}")

    conn.sql(query).show()


def validate_all_relationships():
    """Execute all configured relationship checks."""

    with duckdb.connect(str(DB_PATH), read_only=True) as conn:

        for relationship in RELATIONSHIPS:
            validate_relationship(conn, *relationship)


if __name__ == "__main__":
    validate_all_relationships()