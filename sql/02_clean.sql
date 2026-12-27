-- 02_clean.sql
-- Builds the clean analytics layer. Every rule that removes or changes data
-- is written here and counted in 03_checks.sql.

DROP SCHEMA IF EXISTS analytics CASCADE;
CREATE SCHEMA analytics;

-- One place for the definitions the whole project depends on.
-- data_end is worked out from the data: the last day of the latest COMPLETE
-- month with at least 1,000 orders. A month is complete once the file holds an
-- order on or after its last day, so a half-loaded month is never used.
-- Sep and Oct 2018 hold only 20 orders between them, so treating them as real
-- months would make every recent customer look lost.
CREATE TABLE analytics.params AS
SELECT
    DATE '2017-01-01' AS cohort_start,   -- 2016 is a pilot: 329 orders, with a gap in November
    180               AS repeat_window,  -- days a customer has to come back
    (SELECT (max(m) + INTERVAL '1 month - 1 day')::date
       FROM (SELECT date_trunc('month', order_purchase_timestamp) AS m
               FROM raw.orders GROUP BY 1 HAVING count(*) >= 1000) t
      WHERE (m + INTERVAL '1 month - 1 day')::date
            <= (SELECT max(order_purchase_timestamp)::date FROM raw.orders)) AS data_end;

-- Items rolled up to one row per order. The main category is the category
-- with the highest spend in the order (ties broken alphabetically).
CREATE TABLE analytics.order_value AS
WITH item AS (
    SELECT i.order_id, i.price, i.freight_value,
           COALESCE(t.product_category_name_english,
                    p.product_category_name, 'unknown') AS category
      FROM raw.order_items i
      JOIN raw.products p USING (product_id)
      LEFT JOIN raw.category_translation t USING (product_category_name)
), totals AS (
    SELECT order_id, count(*) AS items, sum(price) AS item_value,
           sum(freight_value) AS freight_value
      FROM item GROUP BY order_id
), ranked AS (
    SELECT order_id, category,
           row_number() OVER (PARTITION BY order_id
                              ORDER BY sum(price) DESC, category) AS rn
      FROM item GROUP BY order_id, category
)
SELECT t.*, r.category
  FROM totals t JOIN ranked r ON r.order_id = t.order_id AND r.rn = 1;

-- One row per VALID order: not cancelled or unavailable, and on or before data_end.
CREATE TABLE analytics.orders AS
WITH pay AS (          -- 1 order can have several payment rows: sum BEFORE joining
    SELECT order_id, sum(payment_value) AS paid
      FROM raw.order_payments GROUP BY order_id
), review AS (         -- a few orders have 2+ reviews: keep the latest answer
    SELECT DISTINCT ON (order_id) order_id, review_score
      FROM raw.order_reviews
     ORDER BY order_id, review_answer_timestamp DESC, review_id
)
SELECT
    o.order_id,
    c.customer_unique_id                              AS customer_id,
    o.order_status,
    o.order_purchase_timestamp                        AS purchased_at,
    o.order_purchase_timestamp::date                  AS order_date,
    o.order_delivered_customer_date::date             AS delivered_date,
    o.order_estimated_delivery_date::date             AS promised_date,
    c.customer_state                                  AS state,
    initcap(c.customer_city)                          AS city,
    COALESCE(v.category, 'unknown')                   AS category,
    COALESCE(v.items, 0)                              AS items,
    v.item_value,
    v.freight_value,
    p.paid,
    r.review_score,
    o.order_delivered_customer_date::date - o.order_purchase_timestamp::date
                                                      AS delivery_days,
    -- NULL (not FALSE) when the order never arrived: unknown is not "on time"
    o.order_delivered_customer_date::date > o.order_estimated_delivery_date::date
                                                      AS is_late,
    o.order_delivered_customer_date::date - o.order_estimated_delivery_date::date
                                                      AS days_late
  FROM raw.orders o
  JOIN raw.customers c USING (customer_id)
  LEFT JOIN analytics.order_value v USING (order_id)
  LEFT JOIN pay p USING (order_id)
  LEFT JOIN review r USING (order_id)
 CROSS JOIN analytics.params x
 WHERE o.order_status NOT IN ('canceled', 'unavailable')
   AND o.order_purchase_timestamp::date <= x.data_end;

CREATE INDEX ON analytics.orders (customer_id, order_date);

-- One row per customer, described by their FIRST order.
-- "Came back" means a valid order on a LATER calendar day. Several orders on
-- the same day are one shopping trip split into parts, not loyalty.
CREATE TABLE analytics.customers AS
WITH numbered AS (
    SELECT o.*,
           row_number() OVER w AS rn,
           first_value(order_date) OVER w AS first_date
      FROM analytics.orders o
    WINDOW w AS (PARTITION BY customer_id ORDER BY purchased_at, order_id)
), later AS (
    SELECT customer_id,
           min(order_date) FILTER (WHERE order_date > first_date) AS second_date,
           count(DISTINCT order_date)                              AS shopping_days,
           count(*)                                                AS orders
      FROM numbered GROUP BY customer_id
)
SELECT
    f.customer_id, f.order_id AS first_order_id, f.order_date AS first_date,
    date_trunc('month', f.order_date)::date AS cohort_month,
    f.order_status, f.delivered_date, f.state, f.city, f.category, f.items,
    f.item_value, f.freight_value, f.review_score, f.delivery_days,
    f.is_late, f.days_late,
    l.orders, l.shopping_days, l.second_date,
    l.second_date - f.order_date AS days_to_return,
    -- has this customer been watched for the full window?
    x.data_end - f.order_date >= x.repeat_window AS is_mature,
    COALESCE(l.second_date - f.order_date <= x.repeat_window, FALSE) AS repeat_180
  FROM numbered f
  JOIN later l USING (customer_id)
 CROSS JOIN analytics.params x
 WHERE f.rn = 1 AND f.order_date >= x.cohort_start;

ALTER TABLE analytics.customers ADD PRIMARY KEY (customer_id);
