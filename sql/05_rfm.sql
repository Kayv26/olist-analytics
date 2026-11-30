-- =============================================================================
-- 05_rfm.sql
-- RFM segmentation at customer (customer_unique_id) level.
--
-- Recency   = days from last valid purchase to snapshot_date (2018-09-01).
-- Frequency = number of valid purchases in the window.
-- Monetary  = total GMV in the window.
--
-- Design choices (and why):
--   * R and M are scored 1-5 with QUINTILE CUT-OFFS (QUANTILE_CONT), not NTILE.
--     NTILE splits tied values into different buckets arbitrarily; cut-offs give
--     every customer with the same value the same score.
--   * F is NOT quintiled. ~97% of customers have exactly 1 order, so quintiles of F
--     would put identical customers in different buckets. F is scored by rule:
--     1 order -> 1, 2 orders -> 2, 3+ orders -> 3.
--   * Segments are defined by explicit rules so they are easy to explain and act on.
-- Outputs: rpt_rfm_customers (one row per customer), rpt_rfm_segments
-- =============================================================================

CREATE OR REPLACE TABLE rpt_rfm_customers AS
WITH base AS (
    SELECT customer_unique_id,
           ANY_VALUE(customer_state)                                       AS customer_state,
           DATE_DIFF('day', MAX(purchased_at)::DATE,
                     (SELECT snapshot_date FROM params))                   AS recency_days,
           COUNT(*)                                                        AS frequency,
           ROUND(SUM(gmv), 2)                                              AS monetary
    FROM fct_customer_orders
    GROUP BY customer_unique_id
), cuts AS (
    SELECT QUANTILE_CONT(recency_days, [0.2, 0.4, 0.6, 0.8]) AS r_cut,
           QUANTILE_CONT(monetary,     [0.2, 0.4, 0.6, 0.8]) AS m_cut
    FROM base
), scored AS (
    SELECT b.*,
           -- lower recency_days = more recent = higher score
           CASE WHEN recency_days <= r_cut[1] THEN 5
                WHEN recency_days <= r_cut[2] THEN 4
                WHEN recency_days <= r_cut[3] THEN 3
                WHEN recency_days <= r_cut[4] THEN 2
                ELSE 1 END                                          AS r_score,
           CASE WHEN frequency >= 3 THEN 3
                WHEN frequency  = 2 THEN 2
                ELSE 1 END                                          AS f_score,
           CASE WHEN monetary <= m_cut[1] THEN 1
                WHEN monetary <= m_cut[2] THEN 2
                WHEN monetary <= m_cut[3] THEN 3
                WHEN monetary <= m_cut[4] THEN 4
                ELSE 5 END                                          AS m_score
    FROM base b CROSS JOIN cuts
)
SELECT *,
       CAST(r_score AS VARCHAR) || CAST(f_score AS VARCHAR) || CAST(m_score AS VARCHAR) AS rfm_code,
       CASE
           WHEN f_score >= 2 AND r_score >= 4                    THEN 'Champions'
           WHEN f_score >= 2 AND r_score  = 3                    THEN 'Loyal'
           WHEN f_score >= 2                                     THEN 'Repeaters at risk'
           WHEN r_score >= 4 AND m_score >= 4                    THEN 'New high-value'
           WHEN r_score >= 4                                     THEN 'New low-value'
           WHEN r_score  = 3 AND m_score >= 4                    THEN 'Big spenders cooling'
           WHEN r_score  = 3                                     THEN 'One-timers cooling'
           WHEN m_score >= 4                                     THEN 'Lost big spenders'
           ELSE                                                       'Lost low-value'
       END AS segment
FROM scored;

CREATE OR REPLACE TABLE rpt_rfm_segments AS
SELECT segment,
       COUNT(*)                                             AS customers,
       ROUND(COUNT(*) / SUM(COUNT(*)) OVER (), 4)           AS share_of_customers,
       ROUND(SUM(monetary), 2)                              AS gmv,
       ROUND(SUM(monetary) / SUM(SUM(monetary)) OVER (), 4) AS share_of_gmv,
       ROUND(AVG(recency_days), 0)                          AS avg_recency_days,
       ROUND(AVG(frequency), 2)                             AS avg_frequency,
       ROUND(AVG(monetary), 2)                              AS avg_monetary,
       CASE segment
           WHEN 'Champions'            THEN 'Reward: early access, loyalty perks; ask for reviews'
           WHEN 'Loyal'                THEN 'Cross-sell adjacent categories'
           WHEN 'Repeaters at risk'    THEN 'Win-back with personalised offer'
           WHEN 'New high-value'       THEN 'Fast 2nd-order nudge within 30 days'
           WHEN 'New low-value'        THEN 'Free-shipping threshold to lift basket'
           WHEN 'Big spenders cooling' THEN 'Targeted voucher on previous category'
           WHEN 'One-timers cooling'   THEN 'Low-cost email/CRM reminder'
           WHEN 'Lost big spenders'    THEN 'One reactivation attempt, then suppress'
           ELSE                             'Suppress from paid retargeting'
       END                                                  AS recommended_action
FROM rpt_rfm_customers
GROUP BY segment
ORDER BY gmv DESC;
