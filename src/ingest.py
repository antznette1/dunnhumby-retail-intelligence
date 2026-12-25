"""Load Dunnhumby source CSV files into the raw warehouse."""

from pathlib import Path

import duckdb


# Define project paths.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"


# Expected record counts verified during source inspection.
EXPECTED_COUNTS = {
    "campaign_desc": 30,
    "campaign_table": 7_208,
    "causal_data": 36_786_524,
    "coupon": 124_548,
    "coupon_redempt": 2_318,
    "hh_demographic": 801,
    "product": 92_353,
    "transaction_data": 2_595_732,
}


def load_data():
    """Load and validate all eight source datasets."""

    # Check that all expected source files exist.
    for table_name in EXPECTED_COUNTS:
        file_path = RAW_DIR / f"{table_name}.csv"

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Missing source file: {file_path}"
            )

    # Connect to our persistent warehouse.
    with duckdb.connect(str(DB_PATH)) as conn:

        # Start a transaction for the entire ingestion process.
        conn.execute("BEGIN TRANSACTION")

        try:
            # Ensure the raw schema exists.
            conn.execute("CREATE SCHEMA IF NOT EXISTS raw")

            for table_name, expected_count in EXPECTED_COUNTS.items():

                file_path = RAW_DIR / f"{table_name}.csv"

                print(f"\nLoading {table_name}...")

                # Load the CSV into its corresponding raw table.
                # Replace existing tables to prevent duplicate loads.
                conn.execute(
                    f"""
                    CREATE OR REPLACE TABLE raw.{table_name} AS
                    SELECT *
                    FROM read_csv(
                        ?,
                        header = true,
                        all_varchar = true
                    )
                    """,
                    [str(file_path)]
                )

                # Count records in the newly created table.
                actual_count = conn.execute(
                    f"SELECT COUNT(*) FROM raw.{table_name}"
                ).fetchone()[0]

                # Validate the loaded record count.
                if actual_count != expected_count:
                    raise ValueError(
                        f"{table_name}: "
                        f"expected {expected_count:,}, "
                        f"found {actual_count:,}"
                    )

                print(f"Validated: {actual_count:,} records")

            # Save changes only after all tables pass validation.
            conn.execute("COMMIT")

        except Exception:
            # Reverse uncommitted changes if ingestion fails.
            conn.execute("ROLLBACK")
            raise

    print("\nWarehouse ingestion completed successfully.")


if __name__ == "__main__":
    load_data()