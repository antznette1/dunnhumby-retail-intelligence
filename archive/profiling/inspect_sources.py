"""Inspect source CSV files before warehouse ingestion."""

from pathlib import Path

import duckdb


# Define the project root and source data directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
RAW_DIR = PROJECT_ROOT / "data" / "raw"


def inspect_sources():
    """Inspect the size, structure and record count of each CSV."""

    # Discover all CSV files in the raw data directory.
    csv_files = sorted(RAW_DIR.glob("*.csv"))

    # Stop execution if no source files are found.
    if not csv_files:
        raise FileNotFoundError(f"No CSV files found in {RAW_DIR}")

    # Create a temporary, in-memory DuckDB connection.
    with duckdb.connect(":memory:") as conn:

        for file_path in csv_files:

            print(f"\n{'=' * 60}")
            print(f"File: {file_path.name}")

            # Calculate the source file size in megabytes.
            size_mb = file_path.stat().st_size / (1024 ** 2)
            print(f"File size: {size_mb:,.2f} MB")

            # Count the records in the CSV file.
            row_count = conn.execute(
                """
                SELECT COUNT(*)
                FROM read_csv(?, header = true, all_varchar = true)
                """,
                [str(file_path)]
            ).fetchone()[0]

            print(f"Record count: {row_count:,}")

            # Inspect the source column names.
            columns = conn.execute(
                """
                DESCRIBE
                SELECT *
                FROM read_csv(?, header = true, all_varchar = true)
                """,
                [str(file_path)]
            ).fetchall()

            print(f"Number of columns: {len(columns)}")
            print("Columns:")

            for column in columns:
                print(f"  - {column[0]}")


if __name__ == "__main__":
    inspect_sources()