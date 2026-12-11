# Design decisions

One short entry per decision: what we chose, why, and what it costs. Newest at the bottom.

## 001: Two-layer data: a `raw` schema with every column as TEXT (2026-12-11)
- **Options:** load straight into typed tables · copy CSVs as-is into `raw`, then cast and clean in SQL · pandas only, no database
- **Chose:** two layers, to preserve the original data and keep cleaning separate from loading.
- **Cost:** an extra layer of tables, and type casting happens once in the cleaning SQL. If the cleaning is wrong, fix the SQL and re-run; nothing has to be re-ingested.

## 002: Bulk load with Postgres COPY (2026-12-11)
- **Options:** pandas `to_sql` (batched INSERTs) · `COPY ... FROM STDIN`
- **Chose:** COPY, for efficient bulk loading. The 1M-row geolocation table loads in seconds, not minutes.
- **Cost:** slightly more code, and it's Postgres-specific (fine: Postgres is the only database).

## 003: Idempotent reload in one transaction (2026-12-11)
- **Options:** append on every run · rebuild the raw tables inside one transaction · skip if the tables exist
- **Chose:** rebuild in one transaction, to prevent duplicates and stale data. Running it twice gives the same result; a failure halfway rolls back and leaves the old data intact.
- **Cost:** every run reloads everything (seconds today; revisit if the data grows a lot).
