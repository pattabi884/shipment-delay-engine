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

## 004: "Late" means delivered on a later calendar day than promised (2026-12-13)
- **Options:** compare full timestamps · compare calendar days · late only after a grace period of 2+ days
- **Chose:** compare calendar days. Every `order_estimated_delivery_date` is stored at 00:00:00, so the promise is a day, not a time. Comparing timestamps would wrongly mark orders delivered on the promised day as late.
- **Cost:** a delivery late in the evening of the promised day still counts as on time (that matches what the customer was promised).

## 005: Seller history counts only outcomes known before checkout; no history = NULL plus a count (2026-12-14)
- **Context:** `seller_late_rate` for an order must use only the seller's past orders. A past order has two clocks: when it was bought, and when its result (late or not) became known at delivery.
- **Options:** count past orders by purchase time · count past orders by delivery time (outcome known before this checkout) · for a seller with no history: 0 · NULL · the overall average
- **Chose:** count only orders delivered before this order's checkout; a seller with no history gets NULL, not 0, because 0 would claim "has history, never late". Add `seller_past_orders` (how many past orders the rate is based on) so the model can tell a 0% from 1 order apart from a 0% from 200 orders.
- **Cost:** new sellers carry no signal in the rate. Orders still in transit at checkout are ignored even if they had already missed their promise (possible refinement in R2).
