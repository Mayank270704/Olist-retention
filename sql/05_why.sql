-- 05_why.sql : break the repeat rate down until a cause shows up (or doesn't)
-- All queries use mature customers so every group had the same 180 days.

-- name: by_delivery
-- Suspect 1: late delivery.
SELECT CASE WHEN days_late <= 0 THEN '0. On time or early'
            WHEN days_late <= 3 THEN '1. 1-3 days late'
            WHEN days_late <= 7 THEN '2. 4-7 days late'
            ELSE '3. 8+ days late' END AS delivery,
       count(*) AS customers, round(avg(review_score), 2) AS avg_review,
       round(100.0 * avg((review_score = 1)::int), 1) AS one_star_pct,
       round(100.0 * avg(repeat_180::int), 2) AS repeat_pct
  FROM analytics.customers WHERE is_mature AND is_late IS NOT NULL
 GROUP BY 1 ORDER BY 1;

-- name: by_review
-- Suspect 2: unhappy customers.
SELECT review_score, count(*) AS customers,
       round(100.0 * avg(repeat_180::int), 2) AS repeat_pct
  FROM analytics.customers WHERE is_mature AND review_score IS NOT NULL
 GROUP BY 1 ORDER BY 1;

-- name: by_price
-- Suspect 3: price. Five equal-sized groups.
WITH q AS (SELECT *, ntile(5) OVER (ORDER BY item_value, customer_id) AS band
             FROM analytics.customers WHERE is_mature AND item_value IS NOT NULL)
SELECT band, min(item_value) AS from_value, max(item_value) AS to_value,
       count(*) AS customers, round(100.0 * avg(repeat_180::int), 2) AS repeat_pct
  FROM q GROUP BY 1 ORDER BY 1;

-- name: by_category
-- Suspect 4: what they bought. Categories under 400 customers are too small to read.
SELECT category, count(*) AS customers, sum(repeat_180::int) AS came_back,
       round(100.0 * avg(repeat_180::int), 2) AS repeat_pct,
       rank() OVER (ORDER BY avg(repeat_180::int) DESC) AS rank
  FROM analytics.customers WHERE is_mature
 GROUP BY 1 HAVING count(*) >= 400 ORDER BY repeat_pct DESC;

-- name: by_state
-- Suspect 5: where they live.
SELECT state, count(*) AS customers, round(100.0 * avg(is_late::int), 1) AS late_pct,
       round(100.0 * avg(repeat_180::int), 2) AS repeat_pct
  FROM analytics.customers WHERE is_mature
 GROUP BY 1 HAVING count(*) >= 400 ORDER BY customers DESC;

-- name: by_basket
-- Suspect 6: basket size.
SELECT least(items, 3) AS items_3_means_3plus, count(*) AS customers,
       round(100.0 * avg(repeat_180::int), 2) AS repeat_pct
  FROM analytics.customers WHERE is_mature AND items > 0 GROUP BY 1 ORDER BY 1;

-- name: happy_path
-- The key question: if everything went RIGHT, do people come back?
SELECT count(*) AS customers, round(100.0 * avg(repeat_180::int), 2) AS repeat_pct
  FROM analytics.customers
 WHERE is_mature AND is_late = FALSE AND review_score = 5;

-- name: same_category_return
-- When they do return, do they buy the same kind of thing?
WITH ret AS (
    SELECT c.customer_id, c.category AS first_category, o.category AS second_category,
           row_number() OVER (PARTITION BY c.customer_id ORDER BY o.purchased_at, o.order_id) AS rn
      FROM analytics.customers c JOIN analytics.orders o
        ON o.customer_id = c.customer_id AND o.order_date = c.second_date
     WHERE c.is_mature AND c.repeat_180)
SELECT count(*) AS returners,
       round(100.0 * avg((first_category = second_category)::int), 1) AS same_category_pct
  FROM ret WHERE rn = 1;

-- name: late_cities
-- Where late deliveries pile up (all delivered valid orders). "excess" = late orders above
-- what the city would have had at the rate of the rest of the country.
-- Only cities with 500+ deliveries; smaller ones (Sao Goncalo, Maceio) can have a higher rate.
WITH t AS (SELECT city, state, count(*) AS n, sum(is_late::int) AS late,
                  avg(review_score) FILTER (WHERE is_late) AS late_review
             FROM analytics.orders WHERE is_late IS NOT NULL GROUP BY 1, 2),
     tot AS (SELECT sum(n) AS n, sum(late) AS late FROM t)
SELECT t.city, t.state, t.n AS delivered, t.late, round(100.0 * t.late / t.n, 1) AS late_pct,
       round(t.late - t.n * (tot.late - t.late) / (tot.n - t.n)) AS excess_late,
       round(t.late_review, 2) AS late_review
  FROM t CROSS JOIN tot WHERE t.n >= 500 ORDER BY excess_late DESC LIMIT 5;
