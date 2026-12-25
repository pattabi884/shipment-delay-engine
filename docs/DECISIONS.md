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

## 006: Build the feature table with SQL files + one Python script (2026-12-16)
- **Options:** everything in one big SQL view · everything in pandas · hybrid: heavy set logic in SQL files, a Python script (`build_features.py`) runs them, does the light transforms and saves the final table
- **Chose:** hybrid. Each tool does what it's good at, and no work is done twice just to practise a language. The same script becomes the "refresh features" job in R3.
- **Cost:** feature logic lives in two places (SQL + Python), so the script must stay the single entry point. In R1, `/predict` looks up precomputed features for existing orders; live feature computation comes in R5.

## 007: Orders with several sellers use the riskiest seller's history (2026-12-23)
- **Context:** ~1,300 orders have items from 2+ sellers, but the model needs one seller-history value per order. Olist records one delivery date per order, so the order is only delivered when its last parcel arrives.
- **Options:** average the sellers' late rates · take the highest (MAX) · use only the first seller
- **Chose:** `MAX(seller_late_rate)`. Averaging hides the risky seller: 2% and 30% average to 16%, but the 30% seller is the one most likely to make the order late. `seller_past_orders` is the count of the seller whose rate was picked, so the row reads "30% based on 15 orders". Add `n_sellers_without_history`, because SQL's MAX skips NULLs and would otherwise hide that one seller is brand new.
- **Cost:** MAX favours sellers with very few past orders (1 late out of 1 = 100% wins every time). The count column lets the model discount those for now. Affects only ~1.3% of orders.
- **Follow-ups (R2):** smoothing: pull small-sample late rates toward the overall rate (6.77%) until there's enough evidence. Also a baseline rate for sellers with no history, worked out from how new sellers have actually performed, instead of leaving it NULL.

## 008: `shipping_limit_date` is not a feature in R1 (2026-12-23)
- **Context:** the seller's deadline to hand the parcel to the courier could be a strong feature, but only if it's known at checkout (the prediction moment).
- **Evidence:** 112,508 of 112,635 items have the deadline at or after payment approval. Approval comes ~10.6 h after checkout on average (deadline is 159.5 h after purchase vs 148.9 h after approval). Days from approval to deadline cluster tightly: 6 days for 44,705 items, and 4–7 days for ~76% of items. That looks like a formula, approval + the seller's handling days, so the deadline most likely doesn't exist yet at checkout.
- **Chose:** leave out `shipping_limit_date` and `seller_handover_days` in R1. Olist only gives the final snapshot of each row, so we can't prove exactly when the value was written; when in doubt, leave it out.
- **Cost:** we may lose a useful pressure signal. Safe replacement idea (R2): a seller's typical handling days and past deadline-miss rate, computed only from orders whose handover was known before this checkout (same rule as 005). If it's ever added back, train with and without it (an ablation) and treat a suspiciously big jump as a leak.
