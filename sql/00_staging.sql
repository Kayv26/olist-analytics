-- =============================================================================
-- 00_staging.sql
-- Clean, typed, one-grain-per-table layer that every analysis builds on.
--
-- Metric definitions (used consistently across the project):
--   * Customer          = customers.customer_unique_id (a person). customer_id is
--                         issued per ORDER, so using it would make every customer
--                         look like a one-time buyer.
--   * Valid purchase    = order with >= 1 item and status NOT IN
--                         ('canceled', 'unavailable').
--   * GMV               = SUM(item price + freight) from order_items.
--   * Product revenue   = SUM(item price) (excludes freight).
--   * Analysis window   = purchases from 2017-01-01 to 2018-08-31. Months
--                         outside this range have < 400 orders and distort trends.
--   * On-time delivery  = delivered date <= estimated delivery date (by day).
-- =============================================================================

-- Analysis window parameters ---------------------------------------------------
CREATE OR REPLACE TABLE params AS
SELECT DATE '2017-01-01' AS window_start,
       DATE '2018-08-31' AS window_end,
       DATE '2018-09-01' AS snapshot_date;   -- "today" for recency calculations

-- 95% Wilson score interval for a proportion k/n -------------------------------
-- Used wherever we compare rates between groups of different sizes.
CREATE OR REPLACE MACRO wilson_low(k, n) AS
    ((k / n) + 1.96 ^ 2 / (2 * n)
      - 1.96 * SQRT((k / n) * (1 - k / n) / n + 1.96 ^ 2 / (4 * n ^ 2)))
    / (1 + 1.96 ^ 2 / n);
CREATE OR REPLACE MACRO wilson_high(k, n) AS
    ((k / n) + 1.96 ^ 2 / (2 * n)
      + 1.96 * SQRT((k / n) * (1 - k / n) / n + 1.96 ^ 2 / (4 * n ^ 2)))
    / (1 + 1.96 ^ 2 / n);

-- Category names, with the 2 untranslated categories filled in -----------------
CREATE OR REPLACE VIEW stg_category AS
SELECT product_category_name, product_category_name_english
FROM category_translation
UNION ALL
SELECT * FROM (VALUES
    ('pc_gamer', 'pc_gamer'),
    ('portateis_cozinha_e_preparadores_de_alimentos', 'kitchen_portables_and_food_preparers')
) AS t(product_category_name, product_category_name_english)
WHERE product_category_name NOT IN (SELECT product_category_name FROM category_translation);

-- Products ------------------------------------------------------------------------
CREATE OR REPLACE VIEW stg_products AS
SELECT p.product_id,
       COALESCE(c.product_category_name_english, 'unknown') AS category,
       p.product_weight_g,
       p.product_photos_qty
FROM products p
LEFT JOIN stg_category c USING (product_category_name);

-- Customers (one row per customer_id = per order) ---------------------------------
CREATE OR REPLACE VIEW stg_customers AS
SELECT customer_id,
       customer_unique_id,
       customer_zip_code_prefix,
       customer_city,
       customer_state
FROM customers;

-- Order item aggregates (one row per order) ----------------------------------------
CREATE OR REPLACE VIEW stg_order_items_agg AS
SELECT order_id,
       COUNT(*)                         AS n_items,
       COUNT(DISTINCT seller_id)        AS n_sellers,
       SUM(price)                       AS product_revenue,
       SUM(freight_value)               AS freight,
       SUM(price + freight_value)       AS gmv
FROM order_items
GROUP BY order_id;

-- Reviews: several orders have >1 review; keep the most recent one per order ------
CREATE OR REPLACE VIEW stg_reviews AS
SELECT order_id, review_score, review_creation_date
FROM (
    SELECT *,
           ROW_NUMBER() OVER (PARTITION BY order_id
                              ORDER BY review_answer_timestamp DESC, review_id) AS rn
    FROM reviews
)
WHERE rn = 1;

-- Payments (one row per order) --------------------------------------------------------
CREATE OR REPLACE VIEW stg_payments_agg AS
SELECT order_id,
       SUM(payment_value)                                      AS amount_paid,
       MAX(payment_installments)                               AS max_installments,
       ARG_MAX(payment_type, payment_value)                    AS main_payment_type
FROM payments
GROUP BY order_id;

-- Core order fact: ONE ROW PER ORDER ----------------------------------------------------
CREATE OR REPLACE TABLE fct_orders AS
SELECT o.order_id,
       c.customer_unique_id,
       o.customer_id,
       c.customer_state,
       c.customer_city,
       o.order_status,
       o.order_purchase_timestamp                                      AS purchased_at,
       CAST(o.order_purchase_timestamp AS DATE)                        AS purchase_date,
       DATE_TRUNC('month', o.order_purchase_timestamp)::DATE           AS purchase_month,
       o.order_approved_at                                             AS approved_at,
       o.order_delivered_carrier_date                                  AS shipped_at,
       o.order_delivered_customer_date                                 AS delivered_at,
       CAST(o.order_estimated_delivery_date AS DATE)                   AS estimated_delivery_date,
       COALESCE(i.n_items, 0)                                          AS n_items,
       COALESCE(i.product_revenue, 0)                                  AS product_revenue,
       COALESCE(i.freight, 0)                                          AS freight,
       COALESCE(i.gmv, 0)                                              AS gmv,
       p.amount_paid,
       p.main_payment_type,
       r.review_score,
       -- Flags ---------------------------------------------------------------------
       (o.order_status NOT IN ('canceled', 'unavailable')
        AND COALESCE(i.n_items, 0) > 0)                                AS is_valid_purchase,
       (o.order_status = 'delivered'
        AND o.order_delivered_customer_date IS NOT NULL)               AS is_delivered,
       CAST(o.order_purchase_timestamp AS DATE)
           BETWEEN pr.window_start AND pr.window_end                   AS in_window,
       -- Delivery performance (delivered orders only) ------------------------------
       CASE WHEN o.order_delivered_customer_date IS NOT NULL THEN
           DATE_DIFF('day', o.order_purchase_timestamp, o.order_delivered_customer_date)
       END                                                             AS delivery_days,
       CASE WHEN o.order_delivered_customer_date IS NOT NULL THEN
           DATE_DIFF('day', CAST(o.order_estimated_delivery_date AS DATE),
                            CAST(o.order_delivered_customer_date AS DATE))
       END                                                             AS days_vs_estimate,  -- > 0 means late
       CASE WHEN o.order_delivered_customer_date IS NOT NULL THEN
           CAST(o.order_delivered_customer_date AS DATE)
               <= CAST(o.order_estimated_delivery_date AS DATE)
       END                                                             AS is_on_time
FROM orders o
JOIN stg_customers c          USING (customer_id)
LEFT JOIN stg_order_items_agg i USING (order_id)
LEFT JOIN stg_payments_agg p    USING (order_id)
LEFT JOIN stg_reviews r         USING (order_id)
CROSS JOIN params pr;

-- Customer-level purchase sequence (valid, in-window purchases only) ----------------------
CREATE OR REPLACE TABLE fct_customer_orders AS
SELECT customer_unique_id,
       order_id,
       purchased_at,
       purchase_month,
       gmv,
       customer_state,
       ROW_NUMBER() OVER (PARTITION BY customer_unique_id ORDER BY purchased_at, order_id) AS order_seq,
       MIN(purchase_month) OVER (PARTITION BY customer_unique_id)                          AS cohort_month
FROM fct_orders
WHERE is_valid_purchase AND in_window;
