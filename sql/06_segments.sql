-- 06_segments.sql : RFM (recency, frequency, monetary), adapted to this store
-- Textbook RFM cuts F into five equal groups. That is meaningless here because
-- about 98% of customers shopped once, so F is simply "once" or "more than once".
DROP TABLE IF EXISTS analytics.segments;
CREATE TABLE analytics.segments AS
WITH base AS (
    SELECT o.customer_id, x.data_end - max(o.order_date) AS recency_days,
           count(DISTINCT o.order_date) AS frequency,
           sum(COALESCE(o.item_value, 0)) AS monetary
      FROM analytics.orders o CROSS JOIN analytics.params x
     GROUP BY o.customer_id, x.data_end
), scored AS (
    SELECT *, ntile(4) OVER (ORDER BY monetary DESC, customer_id) AS value_quartile FROM base)
SELECT customer_id, recency_days, frequency, monetary,
       CASE WHEN frequency > 1 AND recency_days <= 180 THEN '1. Active repeat'
            WHEN frequency > 1                         THEN '2. Lapsed repeat'
            WHEN recency_days <= 90 AND value_quartile = 1 THEN '3. New, high value'
            WHEN recency_days <= 90                    THEN '4. New, other'
            WHEN recency_days <= 180                   THEN '5. Cooling (91-180 days)'
            ELSE '6. One-time, gone (180+ days)' END AS segment
  FROM scored;

-- name: segments
SELECT segment, count(*) AS customers,
       round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct_customers,
       round(avg(monetary), 2) AS avg_spend,
       round(100.0 * sum(monetary) / sum(sum(monetary)) OVER (), 1) AS pct_spend
  FROM analytics.segments GROUP BY 1 ORDER BY 1;
