-- =============================================================================
-- 06_reviews_categories.sql
-- How delivery performance drives review scores, and category-level performance.
-- Outputs: rpt_review_by_delivery, rpt_category_performance
-- =============================================================================

-- Review score vs. delivery timeliness (delivered, reviewed, in-window orders) ------------
CREATE OR REPLACE TABLE rpt_review_by_delivery AS
WITH base AS (
    SELECT review_score,
           CASE WHEN days_vs_estimate <= -7 THEN '1. 7+ days early'
                WHEN days_vs_estimate <=  0 THEN '2. 0-6 days early'
                WHEN days_vs_estimate <=  3 THEN '3. 1-3 days late'
                WHEN days_vs_estimate <=  7 THEN '4. 4-7 days late'
                ELSE                             '5. 8+ days late' END AS delivery_bucket
    FROM fct_orders
    WHERE in_window AND is_delivered AND review_score IS NOT NULL
)
SELECT delivery_bucket,
       COUNT(*)                                        AS orders,
       ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 4)      AS share_of_orders,
       ROUND(AVG(review_score), 3)                     AS avg_review_score,
       ROUND(AVG((review_score <= 2)::INT), 4)         AS pct_negative_1_2,
       ROUND(AVG((review_score  = 5)::INT), 4)         AS pct_5_star
FROM base
GROUP BY delivery_bucket
ORDER BY delivery_bucket;

-- Category performance (item level, valid in-window purchases) ----------------------------
CREATE OR REPLACE TABLE rpt_category_performance AS
WITH items AS (
    SELECT p.category,
           oi.order_id,
           oi.price,
           oi.freight_value,
           o.customer_unique_id,
           o.review_score,
           o.is_on_time,
           o.is_delivered
    FROM order_items oi
    JOIN fct_orders   o USING (order_id)
    JOIN stg_products p USING (product_id)
    WHERE o.is_valid_purchase AND o.in_window
)
SELECT category,
       COUNT(DISTINCT order_id)                                   AS orders,
       COUNT(DISTINCT customer_unique_id)                         AS customers,
       ROUND(SUM(price), 2)                                       AS product_revenue,
       ROUND(SUM(price) / SUM(SUM(price)) OVER (), 4)             AS revenue_share,
       ROUND(AVG(price), 2)                                       AS avg_item_price,
       ROUND(SUM(freight_value) / SUM(price), 4)                  AS freight_to_price_ratio,
       ROUND(AVG(review_score), 3)                                AS avg_review_score,
       ROUND(AVG(is_on_time::INT) FILTER (WHERE is_delivered), 4) AS on_time_rate
FROM items
GROUP BY category
HAVING COUNT(DISTINCT order_id) >= 300
ORDER BY product_revenue DESC;
