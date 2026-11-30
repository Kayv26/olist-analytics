-- =============================================================================
-- 04_repeat_purchase.sql
-- Repeat-purchase behaviour and what drives it.
--
-- Definitions:
--   * Repeat customer (overall) = >= 2 valid purchases in the window.
--   * Return                     = a valid purchase on a LATER CALENDAR DAY than the
--                                  first purchase. ~30% of 2nd orders are placed the
--                                  same day as the 1st (split checkouts, re-orders after
--                                  a payment issue); those are not a customer coming back.
--   * 180-day return rate        = customers who returned within 180 days of their 1st
--                                  purchase, among customers whose 1st purchase was
--                                  <= window_end - 180 days. Every customer gets the same
--                                  observation time, so groups are comparable.
--                                  This is the metric used for all driver comparisons,
--                                  reported with a 95% Wilson confidence interval.
-- Outputs: rpt_repeat_summary, rpt_repeat_by_first_experience,
--          rpt_repeat_by_state, rpt_time_to_second_order
-- =============================================================================

CREATE OR REPLACE TABLE int_customer_first_order AS
WITH firsts AS (
    SELECT customer_unique_id,
           order_id                  AS first_order_id,
           purchased_at              AS first_purchased_at,
           cohort_month,
           customer_state
    FROM fct_customer_orders
    WHERE order_seq = 1
), seconds AS (          -- 2nd order of any kind (may be same day)
    SELECT customer_unique_id, purchased_at AS second_purchased_at
    FROM fct_customer_orders
    WHERE order_seq = 2
), returns AS (          -- first purchase on a later calendar day
    SELECT c.customer_unique_id, MIN(c.purchased_at) AS return_purchased_at
    FROM fct_customer_orders c
    JOIN fct_customer_orders f
      ON f.customer_unique_id = c.customer_unique_id AND f.order_seq = 1
    WHERE CAST(c.purchased_at AS DATE) > CAST(f.purchased_at AS DATE)
    GROUP BY c.customer_unique_id
), counts AS (
    SELECT customer_unique_id, COUNT(*) AS n_orders, SUM(gmv) AS total_gmv
    FROM fct_customer_orders
    GROUP BY customer_unique_id
)
SELECT f.*,
       s.second_purchased_at,
       DATE_DIFF('day', CAST(f.first_purchased_at AS DATE),
                        CAST(s.second_purchased_at AS DATE))              AS days_to_second,
       r.return_purchased_at,
       DATE_DIFF('day', CAST(f.first_purchased_at AS DATE),
                        CAST(r.return_purchased_at AS DATE))              AS days_to_return,
       n.n_orders,
       n.total_gmv,
       -- first-order experience
       o.gmv                                                              AS first_order_gmv,
       o.is_delivered                                                     AS first_delivered,
       o.is_on_time                                                       AS first_on_time,
       o.days_vs_estimate                                                 AS first_days_vs_estimate,
       o.review_score                                                     AS first_review_score,
       o.main_payment_type                                                AS first_payment_type,
       -- eligibility + outcome for the 180-day metric
       CAST(f.first_purchased_at AS DATE)
           <= (SELECT window_end FROM params) - INTERVAL 180 DAY          AS eligible_180d,
       COALESCE(DATE_DIFF('day', CAST(f.first_purchased_at AS DATE),
                                 CAST(r.return_purchased_at AS DATE)) <= 180,
                FALSE)                                                    AS repeat_180d
FROM firsts f
LEFT JOIN seconds s USING (customer_unique_id)
LEFT JOIN returns r USING (customer_unique_id)
JOIN counts n       USING (customer_unique_id)
JOIN fct_orders o   ON o.order_id = f.first_order_id;

-- Headline numbers ------------------------------------------------------------------------
CREATE OR REPLACE TABLE rpt_repeat_summary AS
SELECT COUNT(*)                                                         AS customers,
       COUNT(*) FILTER (WHERE n_orders >= 2)                            AS repeat_customers,
       ROUND(AVG((n_orders >= 2)::INT), 5)                              AS overall_repeat_rate,
       COUNT(*) FILTER (WHERE return_purchased_at IS NOT NULL)          AS returning_customers,
       ROUND(AVG((return_purchased_at IS NOT NULL)::INT), 5)            AS overall_return_rate,
       COUNT(*) FILTER (WHERE eligible_180d)                            AS customers_eligible_180d,
       ROUND(AVG(repeat_180d::INT) FILTER (WHERE eligible_180d), 5)     AS return_rate_180d,
       ROUND(SUM(total_gmv) FILTER (WHERE n_orders >= 2)
             / SUM(total_gmv), 5)                                       AS gmv_share_from_repeaters,
       ROUND(AVG(n_orders), 4)                                          AS avg_orders_per_customer
FROM int_customer_first_order;

-- Does the FIRST order experience predict coming back? -------------------------------------
-- Only first orders that were delivered, so delivery and review fields are populated.
CREATE OR REPLACE TABLE rpt_repeat_by_first_experience AS
WITH base AS (
    SELECT *,
           CASE WHEN first_days_vs_estimate <= -7 THEN '1. 7+ days early'
                WHEN first_days_vs_estimate <=  0 THEN '2. 0-6 days early'
                WHEN first_days_vs_estimate <=  7 THEN '3. 1-7 days late'
                ELSE                                   '4. 8+ days late' END AS delivery_bucket
    FROM int_customer_first_order
    WHERE eligible_180d AND first_delivered
), grouped AS (
    SELECT 'delivery_vs_estimate' AS dimension, delivery_bucket AS bucket,
           COUNT(*) AS customers, SUM(repeat_180d::INT) AS returned
    FROM base GROUP BY delivery_bucket
    UNION ALL
    SELECT 'first_review_score', CAST(first_review_score AS VARCHAR),
           COUNT(*), SUM(repeat_180d::INT)
    FROM base WHERE first_review_score IS NOT NULL GROUP BY first_review_score
    UNION ALL
    SELECT 'first_payment_type', first_payment_type,
           COUNT(*), SUM(repeat_180d::INT)
    FROM base WHERE first_payment_type IS NOT NULL
    GROUP BY first_payment_type HAVING COUNT(*) >= 200
)
SELECT dimension, bucket, customers, returned,
       ROUND(returned / customers, 5)              AS return_rate_180d,
       ROUND(wilson_low(returned, customers), 5)   AS ci95_low,
       ROUND(wilson_high(returned, customers), 5)  AS ci95_high
FROM grouped
ORDER BY dimension, bucket;

-- Return rate by state (states with >= 500 eligible customers) -----------------------------
CREATE OR REPLACE TABLE rpt_repeat_by_state AS
SELECT customer_state,
       COUNT(*)                                                 AS eligible_customers,
       SUM(repeat_180d::INT)                                    AS returned,
       ROUND(AVG(repeat_180d::INT), 5)                          AS return_rate_180d,
       ROUND(wilson_low(SUM(repeat_180d::INT), COUNT(*)), 5)    AS ci95_low,
       ROUND(wilson_high(SUM(repeat_180d::INT), COUNT(*)), 5)   AS ci95_high
FROM int_customer_first_order
WHERE eligible_180d
GROUP BY customer_state
HAVING COUNT(*) >= 500
ORDER BY return_rate_180d DESC;

-- When does the 2nd order happen? (any 2nd order, incl. same day) -------------------------
CREATE OR REPLACE TABLE rpt_time_to_second_order AS
WITH r AS (
    SELECT CASE WHEN days_to_second = 0    THEN '1. Same day'
                WHEN days_to_second <= 30  THEN '2. 1-30 days'
                WHEN days_to_second <= 90  THEN '3. 31-90 days'
                WHEN days_to_second <= 180 THEN '4. 91-180 days'
                ELSE                            '5. 180+ days' END AS bucket
    FROM int_customer_first_order
    WHERE days_to_second IS NOT NULL
)
SELECT bucket,
       COUNT(*)                                     AS repeat_customers,
       ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 4)   AS share
FROM r
GROUP BY bucket
ORDER BY bucket;
