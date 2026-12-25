"""Execute a SQL file against the retail warehouse."""

import argparse
from pathlib import Path

import duckdb


# Define the database location.
PROJECT_ROOT = Path(__file__).resolve().parents[1]
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"


def run_sql(sql_path):
    """Read and execute a SQL file."""

    # Resolve the supplied SQL file path.
    file_path = Path(sql_path).resolve()

    # Check that the SQL file exists.
    if not file_path.is_file():
        raise FileNotFoundError(f"SQL file not found: {file_path}")

    # Read the SQL query from the file.
    query = file_path.read_text(encoding="utf-8")

    # Open a read-only connection to protect our raw data.
    with duckdb.connect(str(DB_PATH), read_only=True) as conn:

        # Execute the query and display the results.
        conn.sql(query).show(
    max_width=250,
    max_rows=100
)


if __name__ == "__main__":

    # Accept the SQL file path as a command-line argument.
    parser = argparse.ArgumentParser(
        description="Execute a SQL query against the retail warehouse."
    )

    parser.add_argument("sql_file", help="Path to the SQL file")

    args = parser.parse_args()

    run_sql(args.sql_file)