-- =====================================================================
-- FEATURE: seller history at checkout time (point-in-time correct)
-- One row per (order, seller): 97,811 rows (a few orders have 2 sellers).
--
--   seller_past_orders = how many of this seller's orders were DELIVERED
--                        before this order's checkout (evidence count)
--   seller_late_rate   = share of those that were late
--                        (NULL = no history yet, which is not the same as 0%)
--
-- Rule B ("two clocks"): a past order counts only if its outcome
-- (delivery) was already known at checkout, not just if it was purchased
-- earlier. Counting by purchase date would leak future outcomes.
-- =====================================================================

WITH labeled AS (
    -- ---------------------------------------------------------------
    -- PART 1: one row per (order, seller), with the late label
    -- seller_id lives in order_items (one row per item), so we join
    -- and use DISTINCT to collapse multiple items from the same seller.
    -- ---------------------------------------------------------------
    SELECT DISTINCT
        o.order_id,
        oi.seller_id,
        o.order_purchase_timestamp::date        AS purchased,   -- clock 1: when it happened
        o.order_delivered_customer_date::date   AS delivered,   -- clock 2: when the outcome became known
        CASE
            WHEN o.order_delivered_customer_date::date
               > o.order_estimated_delivery_date::date THEN 1
            ELSE 0
        END AS is_late
    FROM raw.orders AS o
    JOIN raw.order_items AS oi
        ON o.order_id = oi.order_id
    WHERE o.order_status = 'delivered'
      AND o.order_delivered_customer_date IS NOT NULL
)

-- -------------------------------------------------------------------
-- PART 2: self-join, so each order (cur) looks at the same seller's
-- past orders (past) whose outcome was known before cur's checkout.
-- -------------------------------------------------------------------
SELECT
    cur.order_id,
    cur.seller_id,
    COUNT(past.order_id)  AS seller_past_orders,   -- not COUNT(*): an unmatched LEFT JOIN row would count as 1
    AVG(past.is_late)     AS seller_late_rate      -- NULL when there are no past orders
FROM labeled AS cur
LEFT JOIN labeled AS past                          -- LEFT: keep orders whose seller has no history yet
    ON  past.seller_id = cur.seller_id             -- same seller
    AND past.delivered < cur.purchased             -- outcome known before checkout (also excludes the order itself)
GROUP BY
    cur.order_id,
    cur.seller_id
ORDER BY cur.order_id;
