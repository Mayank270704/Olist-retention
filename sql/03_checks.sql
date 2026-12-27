-- 03_checks.sql
-- Data checks. Each row has a severity:
--   stop = the numbers would be wrong, so refresh.py rolls everything back
--   warn = real-world mess we know about, measured and written down
DROP TABLE IF EXISTS analytics.data_checks;
CREATE TABLE analytics.data_checks (
    id serial, check_name text, severity text, found numeric, allowed numeric,
    note text, passed boolean GENERATED ALWAYS AS (found <= allowed) STORED);

INSERT INTO analytics.data_checks (check_name, severity, found, allowed, note)
-- 1. Is anything duplicated?
SELECT 'Clean orders with a duplicated order_id', 'stop',
       count(*) - count(DISTINCT order_id), 0,
       'A bad join would multiply rows and inflate revenue'
  FROM analytics.orders
UNION ALL
SELECT 'review_id used for more than one order', 'warn',
       count(*) - count(DISTINCT review_id), 1000,
       'Known source issue, so review_id is never used as a key'
  FROM raw.order_reviews
UNION ALL
SELECT 'Orders with more than one review', 'warn', count(*), 1000,
       'Kept the latest answer'
  FROM (SELECT 1 FROM raw.order_reviews GROUP BY order_id HAVING count(*) > 1) t
-- 2. Is anything missing?
UNION ALL
SELECT 'Raw orders with no items', 'warn', count(*), 1000,
       'Almost all are cancelled or unavailable orders'
  FROM raw.orders o WHERE NOT EXISTS (SELECT 1 FROM raw.order_items i WHERE i.order_id = o.order_id)
UNION ALL
SELECT 'Valid orders with no items', 'warn',
       count(*) FILTER (WHERE item_value IS NULL), 50, 'Kept in customer counts, no revenue'
  FROM analytics.orders
UNION ALL
SELECT 'Products with no category', 'warn', count(*), 1000, 'Labelled unknown'
  FROM raw.products WHERE product_category_name IS NULL
UNION ALL
SELECT 'Marked delivered but no delivery date', 'warn', count(*), 50,
       'Left out of late / on-time comparisons'
  FROM raw.orders WHERE order_status = 'delivered' AND order_delivered_customer_date IS NULL
UNION ALL
SELECT 'Orders with a missing customer or date key', 'stop', count(*), 0,
       'Foreign keys in 01_schema.sql also reject orphan rows on load'
  FROM raw.orders o LEFT JOIN raw.customers c USING (customer_id)
 WHERE c.customer_unique_id IS NULL OR o.order_purchase_timestamp IS NULL
UNION ALL
SELECT 'Valid orders with no payment', 'warn', count(*), 5, 'Kept: item value does not use payments'
  FROM analytics.orders WHERE paid IS NULL
-- 3. Is anything impossible?
UNION ALL
SELECT 'Orders delivered before they were bought', 'stop', count(*), 0, 'Would mean broken dates'
  FROM raw.orders WHERE order_delivered_customer_date < order_purchase_timestamp
UNION ALL
SELECT 'Review scores outside 1 to 5', 'stop', count(*), 0, ''
  FROM raw.order_reviews WHERE review_score NOT BETWEEN 1 AND 5
UNION ALL
SELECT 'Negative prices or freight', 'stop', count(*), 0, ''
  FROM raw.order_items WHERE price < 0 OR freight_value < 0
-- 4. Do the money totals agree?
UNION ALL
SELECT 'Item value lost between raw and clean (R$)', 'stop',
       abs((SELECT sum(i.price) FROM raw.order_items i JOIN raw.orders o USING (order_id)
             CROSS JOIN analytics.params x
             WHERE o.order_status NOT IN ('canceled','unavailable')
               AND o.order_purchase_timestamp::date <= x.data_end)
         - (SELECT sum(item_value) FROM analytics.orders)), 0.01,
       'Clean revenue must equal the source for the same orders'
UNION ALL
SELECT 'Payments vs items + freight, % gap', 'warn',
       round(100 * abs(sum(paid) - sum(item_value + freight_value)) / sum(paid), 3), 0.1,
       'Two independent sources of the same total'
  FROM analytics.orders WHERE item_value IS NOT NULL AND paid IS NOT NULL
UNION ALL
SELECT 'Orders where payment differs from items + freight by over R$1', 'warn', count(*), 500,
       'Left as recorded: the total gap is under 0.1%'
  FROM analytics.orders WHERE abs(paid - item_value - freight_value) > 1
-- 5. Does every customer land in the customer table?
UNION ALL
SELECT 'Customers missing from the customer table', 'stop',
       abs((SELECT count(*) FROM (SELECT customer_id FROM analytics.orders GROUP BY 1
              HAVING min(order_date) >= (SELECT cohort_start FROM analytics.params)) t)
         - (SELECT count(*) FROM analytics.customers)), 0, '';

-- What was removed, and why (every raw order ends in exactly one row here)
DROP TABLE IF EXISTS analytics.removed_orders;
CREATE TABLE analytics.removed_orders AS
SELECT CASE WHEN o.order_status = 'canceled'    THEN '1. Removed: cancelled'
            WHEN o.order_status = 'unavailable' THEN '2. Removed: unavailable'
            WHEN o.order_purchase_timestamp::date > x.data_end
                                                THEN '3. Removed: after data_end (partial months)'
            ELSE '4. Kept: valid orders' END AS outcome,
       count(*) AS orders,
       round(COALESCE(sum(v.item_value), 0), 2) AS item_value
  FROM raw.orders o LEFT JOIN analytics.order_value v USING (order_id)
 CROSS JOIN analytics.params x
 GROUP BY 1;
