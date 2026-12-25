-- =====================================================================
-- FEATURE: same_state (one row per order)
--   1 = EVERY seller in the order ships from the customer's state
--   0 = at least one seller is in a different state
-- Rule "all" (consistent with decision 007): one out-of-state parcel can
-- hold up the whole order. Expect 98,666 rows (every order with items).
-- =====================================================================

WITH seller_states AS (
    -- ---------------------------------------------------------------
    -- PART 1: one row per ITEM, comparing customer state vs seller state
    -- (fans out on purpose: PART 2 collapses it back to one row per order)
    -- ---------------------------------------------------------------
    SELECT
        o.order_id,
        CASE
            WHEN c.customer_state = s.seller_state THEN 1
            ELSE 0
        END AS seller_same_state
    FROM raw.orders AS o
    JOIN raw.customers AS c                -- customer_state lives here
        ON o.customer_id = c.customer_id
    JOIN raw.order_items AS oi             -- links an order to its sellers
        ON o.order_id = oi.order_id
    JOIN raw.sellers AS s                  -- seller_state lives here
        ON oi.seller_id = s.seller_id
)

-- -------------------------------------------------------------------
-- PART 2: collapse to one row per order
-- MIN over 1s and 0s = 1 only if every row is 1 (SQL's version of all())
-- -------------------------------------------------------------------
SELECT
    order_id,
    MIN(seller_same_state) AS same_state
FROM seller_states
GROUP BY order_id;
