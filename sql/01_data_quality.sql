-- =============================================================================
-- 01_data_quality.sql
-- Each check returns one row: check name, rows affected, and how it is handled.
-- Output: rpt_data_quality
-- =============================================================================

CREATE OR REPLACE TABLE rpt_data_quality AS
SELECT * FROM (
    SELECT 1 AS check_no, 'orders.order_id is unique' AS check_name,
           (SELECT COUNT(*) - COUNT(DISTINCT order_id) FROM orders) AS rows_affected,
           'Primary key confirmed; no action' AS handling
    UNION ALL
    SELECT 2, 'customer_id maps 1:1 to orders (not to people)',
           (SELECT COUNT(DISTINCT customer_id) - COUNT(DISTINCT customer_unique_id) FROM customers),
           'Use customer_unique_id for every customer-level metric'
    UNION ALL
    SELECT 3, 'Orders with no items',
           (SELECT COUNT(*) FROM orders o
             WHERE NOT EXISTS (SELECT 1 FROM order_items i WHERE i.order_id = o.order_id)),
           'Excluded from valid purchases (almost all canceled/unavailable)'
    UNION ALL
    SELECT 4, 'Orders with no payment record',
           (SELECT COUNT(*) FROM orders o
             WHERE NOT EXISTS (SELECT 1 FROM payments p WHERE p.order_id = o.order_id)),
           'GMV taken from order_items, so unaffected'
    UNION ALL
    SELECT 5, 'Orders where payments differ from items+freight by > R$1',
           (SELECT COUNT(*) FROM stg_order_items_agg i JOIN stg_payments_agg p USING (order_id)
             WHERE ABS(i.gmv - p.amount_paid) > 1),
           'Mostly installment interest; GMV uses items+freight'
    UNION ALL
    SELECT 6, 'Orders with more than one review',
           (SELECT COUNT(*) FROM (SELECT order_id FROM reviews GROUP BY 1 HAVING COUNT(*) > 1)),
           'Keep latest review per order (stg_reviews)'
    UNION ALL
    SELECT 7, 'Orders with no review',
           (SELECT COUNT(*) FROM orders o
             WHERE NOT EXISTS (SELECT 1 FROM reviews r WHERE r.order_id = o.order_id)),
           'Excluded from review-score averages only'
    UNION ALL
    SELECT 8, 'Delivered status but no delivery date',
           (SELECT COUNT(*) FROM orders
             WHERE order_status = 'delivered' AND order_delivered_customer_date IS NULL),
           'Excluded from delivery-time metrics'
    UNION ALL
    SELECT 9, 'Delivered before purchase (impossible timestamp)',
           (SELECT COUNT(*) FROM orders
             WHERE order_delivered_customer_date < order_purchase_timestamp),
           'None found / would be excluded'
    UNION ALL
    SELECT 10, 'Products with no category',
           (SELECT COUNT(*) FROM products WHERE product_category_name IS NULL),
           'Labelled "unknown"'
    UNION ALL
    SELECT 11, 'Categories missing an English translation',
           (SELECT COUNT(DISTINCT p.product_category_name) FROM products p
             LEFT JOIN category_translation t USING (product_category_name)
             WHERE p.product_category_name IS NOT NULL AND t.product_category_name IS NULL),
           'Translated manually in stg_category'
    UNION ALL
    SELECT 12, 'Orders outside analysis window (2017-01 to 2018-08)',
           (SELECT COUNT(*) FROM fct_orders WHERE NOT in_window),
           'Excluded: months with < 400 orders distort trends'
)
ORDER BY check_no;
