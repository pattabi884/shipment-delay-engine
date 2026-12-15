-- =====================================================================
-- LABEL: was each delivered order late?
-- One row per delivered order (96,470 rows).
-- "Late" = delivered on a later calendar DAY than promised
-- (docs/DECISIONS.md, entry 004).
-- =====================================================================

SELECT
    order_id,
    order_purchase_timestamp                AS purchased_at,    -- the prediction moment (checkout)
    order_estimated_delivery_date::date     AS promised_date,   -- the promise (a day; stored at 00:00)
    order_delivered_customer_date::date     AS delivered_date,  -- the outcome (known only after delivery)

    -- days_late: positive = late by N days, negative = early
    order_delivered_customer_date::date
        - order_estimated_delivery_date::date AS days_late,

    -- is_late: 1 if delivered on a later day than promised, else 0
    CASE
        WHEN order_delivered_customer_date::date
           > order_estimated_delivery_date::date THEN 1
        ELSE 0
    END AS is_late

FROM raw.orders
-- Only orders with a known outcome can get a label:
-- delivered AND an actual delivery date (8 "delivered" orders have none)
WHERE order_status = 'delivered'
  AND order_delivered_customer_date IS NOT NULL;
