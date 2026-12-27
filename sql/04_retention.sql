-- 04_retention.sql : how bad is it, and since when?

-- name: headline
-- The main number. Only customers watched for the full window are counted.
-- The naive figure is higher for two reasons: it counts one shopping trip split
-- into several same-day orders, and it counts returns after day 180, which
-- older customers have had more time to make.
SELECT count(*)                                         AS mature_customers,
       count(*) FILTER (WHERE repeat_180)               AS came_back,
       round(100.0 * avg(repeat_180::int), 2)           AS repeat_180_pct,
       round(100.0 * avg((orders > 1)::int), 2)         AS naive_2plus_orders_pct,
       round(100.0 * avg((orders > 1 AND shopping_days = 1)::int), 2)
                                                        AS same_day_split_pct
  FROM analytics.customers WHERE is_mature;

-- name: monthly_trend
-- Did it fall at some point, or was it always low?
WITH m AS (
    SELECT cohort_month, count(*) AS new_customers,
           100.0 * avg(repeat_180::int) AS repeat_pct,
           bool_and(is_mature)          AS complete
      FROM analytics.customers GROUP BY 1)
SELECT cohort_month, new_customers, round(repeat_pct, 2) AS repeat_pct,
       round(repeat_pct - lag(repeat_pct) OVER (ORDER BY cohort_month), 2) AS change_vs_prev,
       round(avg(repeat_pct) OVER (ORDER BY cohort_month
                                   ROWS BETWEEN 2 PRECEDING AND CURRENT ROW), 2) AS avg_3_months
  FROM m WHERE complete ORDER BY 1;

-- name: cohort_grid
-- Classic cohort retention: % of each month's new customers who bought in
-- the Nth calendar month after joining. Cells not yet observed are left out.
WITH activity AS (
    SELECT DISTINCT c.customer_id, c.cohort_month,
           (date_part('year',  age(date_trunc('month', o.order_date), c.cohort_month)) * 12
          + date_part('month', age(date_trunc('month', o.order_date), c.cohort_month)))::int AS month_n
      FROM analytics.customers c JOIN analytics.orders o USING (customer_id)
     WHERE o.order_date > c.first_date
), size AS (
    SELECT cohort_month, count(*) AS n FROM analytics.customers GROUP BY 1
), grid AS (
    SELECT s.cohort_month, s.n, g AS month_n
      FROM size s CROSS JOIN analytics.params x
     CROSS JOIN LATERAL generate_series(1, 12) g
     WHERE s.cohort_month + make_interval(months => g) <= x.data_end)
SELECT g.cohort_month, g.n AS new_customers, g.month_n,
       round(100.0 * count(a.customer_id) / g.n, 3) AS active_pct
  FROM grid g LEFT JOIN activity a USING (cohort_month, month_n)
 GROUP BY 1, 2, 3 ORDER BY 1, 3;

-- name: days_to_return
-- When do people come back? Mean and median disagree, so show both.
SELECT count(*) AS returners, round(avg(days_to_return), 1) AS mean_days,
       percentile_cont(0.25) WITHIN GROUP (ORDER BY days_to_return) AS p25,
       percentile_cont(0.50) WITHIN GROUP (ORDER BY days_to_return) AS median_days,
       percentile_cont(0.75) WITHIN GROUP (ORDER BY days_to_return) AS p75,
       round(100.0 * avg((days_to_return <= 30)::int), 1) AS within_30_pct
  FROM analytics.customers WHERE is_mature AND repeat_180;

-- name: revenue_mix
-- How much of the business depends on customers returning?
-- The share rises over 2017 partly because the history starts in late 2016: at
-- first there was nobody to return. Do not read the rise as growing loyalty.
SELECT date_trunc('month', o.order_date)::date AS month,
       round(sum(o.item_value)) AS item_value,
       round(100.0 * sum(o.item_value) FILTER (WHERE o.order_date > f.first_date)
             / sum(o.item_value), 2) AS from_returning_pct
  FROM analytics.orders o
  JOIN (SELECT customer_id, min(order_date) AS first_date
          FROM analytics.orders GROUP BY 1) f USING (customer_id)
 WHERE o.order_date >= (SELECT cohort_start FROM analytics.params)
 GROUP BY 1 ORDER BY 1;
