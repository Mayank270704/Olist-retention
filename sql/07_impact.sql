-- 07_impact.sql : what is each option worth? (item value in R$, before costs)

-- name: impact_inputs
-- Average over the last 6 full months for volume; repeat-order value from real second orders.
WITH vol AS (
    SELECT count(*) / 6.0 AS new_customers_per_month
      FROM analytics.customers, analytics.params x
     WHERE first_date > (date_trunc('month', x.data_end) - INTERVAL '5 months')::date - 1
), second_order AS (
    SELECT avg(day_value) AS mean_value,
           percentile_cont(0.5) WITHIN GROUP (ORDER BY day_value) AS median_value
      FROM (SELECT c.customer_id, sum(o.item_value) AS day_value
              FROM analytics.customers c JOIN analytics.orders o
                ON o.customer_id = c.customer_id AND o.order_date = c.second_date
             WHERE c.is_mature AND c.repeat_180 GROUP BY 1) t
), late AS (
    SELECT count(*) FILTER (WHERE is_late) AS late_customers,
           avg(is_late::int) AS late_share,
           avg(repeat_180::int) FILTER (WHERE NOT is_late) AS rate_on_time,
           avg(repeat_180::int) FILTER (WHERE is_late)     AS rate_late
      FROM analytics.customers WHERE is_mature AND is_late IS NOT NULL
)
SELECT round(new_customers_per_month) AS new_customers_per_month,
       round(mean_value, 2) AS repeat_order_mean, round(median_value::numeric, 2) AS repeat_order_median,
       late_customers, round(100 * late_share, 2) AS late_share_pct,
       round(100 * (rate_on_time - rate_late), 3) AS late_gap_points,
       -- Option A: every first order on time, taking the gap at face value
       round(new_customers_per_month * late_share * (rate_on_time - rate_late), 1) AS a_extra_customers_per_month,
       round(new_customers_per_month * late_share * (rate_on_time - rate_late) * mean_value) AS a_value_per_month,
       -- Option B: a second-order offer that adds 0.5 / 1.0 points to the repeat rate
       round(new_customers_per_month * 0.005 * mean_value) AS b_value_half_point,
       round(new_customers_per_month * 0.010 * mean_value) AS b_value_one_point
  FROM vol, second_order, late;

-- name: scenarios
-- Low, expected and high monthly value of two ways to win a second order.
-- ASSUMPTIONS, not data (Olist publishes no profit figures): 20% margin on item
-- value, a 10% coupon, and the lift in each case. Change them here.
WITH a AS (SELECT 0.20 AS margin, 0.10 AS coupon),
base AS (
    SELECT (SELECT count(*) / 6.0 FROM analytics.customers, analytics.params x
             WHERE first_date > (date_trunc('month', x.data_end) - INTERVAL '5 months')::date - 1) AS n,
           (SELECT avg(repeat_180::int) FROM analytics.customers WHERE is_mature) AS rate,
           (SELECT avg(v) FROM (SELECT sum(o.item_value) AS v
                                  FROM analytics.customers c JOIN analytics.orders o
                                    ON o.customer_id = c.customer_id AND o.order_date = c.second_date
                                 WHERE c.is_mature AND c.repeat_180 GROUP BY c.customer_id) t) AS value
), s (ord, scenario, lift) AS (VALUES (1, 'Low', 0.0025), (2, 'Expected', 0.005), (3, 'High', 0.01))
SELECT scenario, 100 * lift AS lift_points,
       round(n * lift * value)                                   AS extra_sales,
       round(n * lift * value * margin)                          AS reminder_profit,
       -- the coupon is also paid to everyone who would have come back anyway
       round(n * value * (lift * (margin - coupon) - rate * coupon)) AS coupon_profit,
       round(100 * rate * coupon / (margin - coupon), 2)         AS coupon_break_even_points
  FROM s, base, a ORDER BY ord;
