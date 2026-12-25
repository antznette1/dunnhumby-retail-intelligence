"""Initialise the warehouse audit infrastructure."""

from pathlib import Path

import duckdb


# Resolve paths relative to the project directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

DATABASE_PATH = (
    PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"
)

SQL_PATH = (
    PROJECT_ROOT / "sql" / "create_audit_schema.sql"
)


def initialise_audit() -> None:
    """Create audit tables within a database transaction."""

    # Prevent accidental creation of a new empty database.
    if not DATABASE_PATH.is_file():
        raise FileNotFoundError(
            f"Warehouse database not found: {DATABASE_PATH}"
        )

    if not SQL_PATH.is_file():
        raise FileNotFoundError(
            f"Audit SQL file not found: {SQL_PATH}"
        )

    ddl = SQL_PATH.read_text(encoding="utf-8")

    # Schema creation requires a writable connection.
    with duckdb.connect(str(DATABASE_PATH)) as conn:

        conn.execute("BEGIN TRANSACTION")

        try:
            conn.execute(ddl)

            conn.execute("COMMIT")

        except Exception:
            # Prevent partially created audit infrastructure.
            conn.execute("ROLLBACK")
            raise

        # Verify that the expected audit tables exist.
        tables = conn.execute(
            """
            SELECT table_name
            FROM information_schema.tables
            WHERE table_schema = 'audit'
            ORDER BY table_name
            """
        ).fetchall()

        print("Audit infrastructure initialised successfully.")

        for (table_name,) in tables:
            print(f"  audit.{table_name}")


if __name__ == "__main__":
    initialise_audit()