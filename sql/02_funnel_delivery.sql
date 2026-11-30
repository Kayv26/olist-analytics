-- =============================================================================
-- 02_funnel_delivery.sql
-- Order fulfilment funnel and delivery performance.
-- Outputs: rpt_kpis, rpt_monthly_kpis, rpt_funnel, rpt_delivery_by_state
-- =============================================================================

-- Headline KPIs for the analysis window -----------------------------------------------
CREATE OR REPLACE TABLE rpt_kpis AS
SELECT COUNT(*) FILTER (WHERE is_valid_purchase)                            AS valid_orders,
       COUNT(DISTINCT customer_unique_id) FILTER (WHERE is_valid_purchase)  AS customers,
       ROUND(SUM(gmv) FILTER (WHERE is_valid_purchase), 2)                  AS gmv,
       ROUND(AVG(gmv) FILTER (WHERE is_valid_purchase), 2)                  AS aov,
       ROUND(AVG(is_on_time::INT) FILTER (WHERE is_delivered), 4)           AS on_time_rate,
       ROUND(MEDIAN(delivery_days) FILTER (WHERE is_delivered), 1)          AS median_delivery_days,
       ROUND(AVG(review_score) FILTER (WHERE is_delivered), 3)              AS avg_review_score,
       ROUND(AVG((order_status IN ('canceled', 'unavailable'))::INT), 4)    AS cancel_unavailable_rate
FROM fct_orders
WHERE in_window;

-- Monthly trend ----------------------------------------------------------------------------
CREATE OR REPLACE TABLE rpt_monthly_kpis AS
SELECT purchase_month,
       COUNT(*) FILTER (WHERE is_valid_purchase)                            AS valid_orders,
       COUNT(DISTINCT customer_unique_id) FILTER (WHERE is_valid_purchase)  AS active_customers,
       ROUND(SUM(gmv) FILTER (WHERE is_valid_purchase), 2)                  AS gmv,
       ROUND(AVG(gmv) FILTER (WHERE is_valid_purchase), 2)                  AS aov,
       ROUND(AVG(is_on_time::INT) FILTER (WHERE is_delivered), 4)           AS on_time_rate,
       ROUND(AVG(review_score) FILTER (WHERE is_delivered), 3)              AS avg_review_score
FROM fct_orders
WHERE in_window
GROUP BY purchase_month
ORDER BY purchase_month;

-- Fulfilment funnel: each stage = orders that reached at least that stage -------------------
-- Uses timestamps, not just the final status, so a delivered order counts at every stage.
CREATE OR REPLACE TABLE rpt_funnel AS
WITH base AS (
    SELECT * FROM fct_orders WHERE in_window
), stages AS (
    SELECT 1 AS stage_no, 'Placed'    AS stage, COUNT(*) AS orders FROM base
    UNION ALL
    SELECT 2, 'Approved',  COUNT(*) FROM base WHERE approved_at IS NOT NULL
    UNION ALL
    SELECT 3, 'Shipped',   COUNT(*) FROM base WHERE shipped_at  IS NOT NULL
    UNION ALL
    SELECT 4, 'Delivered', COUNT(*) FROM base WHERE is_delivered
    UNION ALL
    SELECT 5, 'Delivered on time', COUNT(*) FROM base WHERE is_delivered AND is_on_time
)
SELECT stage_no,
       stage,
       orders,
       ROUND(orders / FIRST_VALUE(orders) OVER (ORDER BY stage_no), 4)  AS pct_of_placed,
       ROUND(orders / LAG(orders) OVER (ORDER BY stage_no), 4)           AS pct_of_previous
FROM stages
ORDER BY stage_no;

-- Delivery performance by customer state ----------------------------------------------------
CREATE OR REPLACE TABLE rpt_delivery_by_state AS
SELECT customer_state,
       COUNT(*)                                     AS delivered_orders,
       ROUND(AVG(delivery_days), 1)                 AS avg_delivery_days,
       ROUND(AVG(is_on_time::INT), 4)               AS on_time_rate,
       ROUND(AVG(review_score), 3)                  AS avg_review_score,
       ROUND(AVG(freight / NULLIF(gmv, 0)), 4)      AS freight_share_of_gmv
FROM fct_orders
WHERE in_window AND is_delivered
GROUP BY customer_state
HAVING COUNT(*) >= 100           -- avoid noisy small states
ORDER BY avg_delivery_days DESC, customer_state;
