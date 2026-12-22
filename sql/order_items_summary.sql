-- =====================================================================
-- FEATURES: item totals per order
-- One row per order that has items (98,666 rows; not filtered to
-- delivered orders, build_features.py keeps only labeled ones later).
-- All raw columns are TEXT (decision 001), so numbers are cast first.
-- =====================================================================

SELECT
    oi.order_id,
    COUNT(*)                                AS total_items,             -- one order_items row = one item
    SUM(oi.price::numeric)                  AS total_price,
    SUM(oi.freight_value::numeric)          AS total_freight,           -- shipping fee charged at checkout
    SUM(p.product_weight_g::numeric)        AS total_weight_g,          -- SUM skips NULL weights
    COUNT(DISTINCT oi.seller_id)            AS n_sellers,               -- 2+ means a multi-seller order
    MIN(oi.shipping_limit_date::timestamp)  AS earliest_shipping_limit  -- the tightest seller deadline (check when it's written: decision 006)
FROM raw.order_items AS oi
-- items -> products is many-to-one: each item matches exactly one product,
-- so this join adds the weight without multiplying rows (no fan-out)
JOIN raw.products AS p
    ON oi.product_id = p.product_id
GROUP BY oi.order_id;
