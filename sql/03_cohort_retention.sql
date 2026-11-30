-- =============================================================================
-- 03_cohort_retention.sql
-- Monthly acquisition cohorts and retention curves.
--
-- Cohort       = month of a customer's FIRST valid purchase (customer_unique_id).
-- Month k      = calendar months between cohort month and activity month.
-- Retention(k) = customers from the cohort with >= 1 valid purchase in month k
--                / cohort size.
-- Right-censoring: a cell is only reported if month k is fully observed
-- (cohort_month + k <= last month of the window). Unobserved cells are left out
-- rather than shown as 0%, which would understate retention.
-- Outputs: rpt_cohort_retention (long format), rpt_retention_curve
-- =============================================================================

CREATE OR REPLACE TABLE rpt_cohort_retention AS
WITH cohort_size AS (
    SELECT cohort_month, COUNT(DISTINCT customer_unique_id) AS cohort_customers
    FROM fct_customer_orders
    GROUP BY cohort_month
), activity AS (
    SELECT DISTINCT
           customer_unique_id,
           cohort_month,
           DATE_DIFF('month', cohort_month, purchase_month) AS month_number
    FROM fct_customer_orders
), last_month AS (
    SELECT DATE_TRUNC('month', window_end)::DATE AS last_month FROM params
), grid AS (
    -- every (cohort, k) cell that is fully observable, including cells with 0 actives
    SELECT cs.cohort_month, cs.cohort_customers, k.month_number
    FROM cohort_size cs
    CROSS JOIN range(0, 20) AS k(month_number)
    CROSS JOIN last_month lm
    WHERE cs.cohort_month + INTERVAL (k.month_number) MONTH <= lm.last_month
)
SELECT g.cohort_month,
       g.cohort_customers,
       g.month_number,
       COUNT(a.customer_unique_id)                                AS active_customers,
       ROUND(COUNT(a.customer_unique_id) / g.cohort_customers, 5) AS retention_rate
FROM grid g
LEFT JOIN activity a
       ON a.cohort_month = g.cohort_month
      AND a.month_number = g.month_number
GROUP BY g.cohort_month, g.cohort_customers, g.month_number
ORDER BY g.cohort_month, g.month_number;

-- Average retention curve, weighted by cohort size (big cohorts count more) --------------
CREATE OR REPLACE TABLE rpt_retention_curve AS
SELECT month_number,
       COUNT(*)                                                    AS cohorts_observed,
       SUM(cohort_customers)                                       AS customers_observed,
       ROUND(SUM(active_customers) / SUM(cohort_customers), 5)     AS weighted_retention_rate
FROM rpt_cohort_retention
GROUP BY month_number
HAVING COUNT(*) >= 3          -- need at least 3 cohorts for a stable average
ORDER BY month_number;
