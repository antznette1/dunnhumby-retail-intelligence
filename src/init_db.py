"""Initialise the DuckDB retail data warehouse."""

from pathlib import Path

import duckdb


# Identify the root directory of the project.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

# Define the location of our persistent database.
DB_PATH = PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"


def initialise_database():
    """Create the database and its raw schema."""

    # Ensure the warehouse directory exists.
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)

    # Connect to the database or create it if it does not exist.
    with duckdb.connect(str(DB_PATH)) as conn:

        # Create a schema for our original source data.
        conn.execute("CREATE SCHEMA IF NOT EXISTS raw")

    print(f"Database initialised successfully: {DB_PATH}")


if __name__ == "__main__":
    initialise_database()