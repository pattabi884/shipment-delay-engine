"""Load the Olist CSVs into Postgres, exactly as they are.

Design decisions (see docs/DECISIONS.md):
  001 - two layers: every CSV lands in the `raw` schema with all columns as TEXT;
        cleaning and type casting happen later in SQL.
  002 - rows are loaded with Postgres COPY (bulk path), not row-by-row INSERTs.
  003 - idempotent reload: every run rebuilds the raw tables inside ONE transaction,
        so running it twice gives the same result, and a failure changes nothing.

Run from the repo root, with .venv active and Postgres up:
    python src/shipment_delay/load_raw.py
"""

import csv
import os
from pathlib import Path

import psycopg
from dotenv import load_dotenv

REPO_ROOT = Path(__file__).resolve().parents[2]
RAW_DIR = REPO_ROOT / "data" / "raw"


def table_name_for(csv_path: Path) -> str:
    """olist_orders_dataset.csv -> orders"""
    return csv_path.stem.removeprefix("olist_").removesuffix("_dataset")


def read_header(csv_path: Path) -> list[str]:
    """Return the column names from the first line of the CSV."""
    with csv_path.open(newline="", encoding="utf-8") as f:
        return next(csv.reader(f))


def load_one(cur: psycopg.Cursor, csv_path: Path) -> tuple[str, int]:
    """Rebuild raw.<table> from one CSV and return (table, row_count)."""
    table = table_name_for(csv_path)
    columns = read_header(csv_path)
    columns_sql = ", ".join(f'"{col}" TEXT' for col in columns)

    # Decision 003: rebuild from scratch on every run (inside the caller's transaction)
    cur.execute(f'DROP TABLE IF EXISTS raw."{table}"')
    cur.execute(f'CREATE TABLE raw."{table}" ({columns_sql})')

    # Decision 002: stream the file into Postgres's bulk-load path
    copy_sql = f'COPY raw."{table}" FROM STDIN WITH (FORMAT csv, HEADER true)'
    with csv_path.open("rb") as f, cur.copy(copy_sql) as copy:
        while chunk := f.read(1024 * 1024):  # 1 MB at a time
            copy.write(chunk)

    cur.execute(f'SELECT count(*) FROM raw."{table}"')
    row_count = cur.fetchone()[0]
    return table, row_count


def main() -> None:
    load_dotenv(REPO_ROOT / ".env")
    # .env holds a SQLAlchemy-style URL; plain psycopg wants postgresql://
    database_url = os.environ["DATABASE_URL"].replace("postgresql+psycopg://", "postgresql://")

    csv_files = sorted(RAW_DIR.glob("*.csv"))
    if not csv_files:
        raise SystemExit(f"No CSV files found in {RAW_DIR}")

    # Decision 003: the `with` block is one transaction.
    # It commits if everything succeeds and rolls back if anything raises.
    with psycopg.connect(database_url) as conn:
        with conn.cursor() as cur:
            cur.execute("CREATE SCHEMA IF NOT EXISTS raw")
            for csv_path in csv_files:
                table, row_count = load_one(cur, csv_path)
                print(f"raw.{table:<36} {row_count:>10,} rows")

    print("Done: all tables committed in one transaction.")


if __name__ == "__main__":
    main()
