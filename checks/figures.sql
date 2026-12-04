-- Reproduces the figures in the Power BI report from the public Olist CSV files.
-- run_checks.py loads the files and builds two helper tables:
--   order_delivery: orders plus a delivery group (On time, Late, Delivered no date, Not delivered)
--   order_facts:    one row per order with days, basket, seller handover, lowest review and order number
-- Each query starts with a "-- name:" line, which run_checks.py prints as a heading.
-- "Late %" always means late orders / delivered orders that have both dates.

-- name: Overview: headline figures
SELECT ROUND((SELECT SUM(price) FROM items), 2) AS item_sales,
       (SELECT COUNT(*) FROM orders) AS orders,
       (SELECT COUNT(DISTINCT customer_unique_id) FROM customers) AS customers,
       ROUND(100.0 * SUM(delivery = 'On time') / SUM(delivery IN ('On time', 'Late')), 2) AS on_time_pct,
       SUM(delivery = 'Late') AS late_orders,
       (SELECT ROUND(AVG(review_score), 2) FROM reviews) AS average_score
FROM order_delivery;

-- name: Overview: item sales by purchase month
SELECT SUBSTR(o.order_purchase_timestamp, 1, 7) AS month,
       ROUND(SUM(i.price), 2) AS item_sales
FROM items i
JOIN orders o ON o.order_id = i.order_id
GROUP BY month
ORDER BY month;

-- name: Growth: busiest days, and the November 2017 daily average
SELECT DATE(order_purchase_timestamp) AS day,
       COUNT(*) AS orders,
       ROUND(COUNT(*) / (SELECT COUNT(*) / 30.0 FROM orders
                         WHERE order_purchase_timestamp LIKE '2017-11%'), 1) AS times_november_average
FROM orders
GROUP BY day
ORDER BY orders DESC
LIMIT 3;

-- name: Growth: orders by weekday (0 = Sunday)
SELECT STRFTIME('%w', order_purchase_timestamp) AS weekday, COUNT(*) AS orders
FROM orders
GROUP BY weekday
ORDER BY orders DESC;

-- name: Growth: card payments split into instalments
SELECT COUNT(*) AS card_payments,
       ROUND(100.0 * SUM(payment_installments > 1) / COUNT(*), 1) AS split_pct
FROM payments
WHERE payment_type = 'credit_card';

-- name: Promise: average promised and actual days, delivered orders with both dates
SELECT ROUND(AVG(promised_days), 2) AS promised_days,
       ROUND(AVG(actual_days), 2) AS actual_days
FROM order_facts
WHERE delivery IN ('On time', 'Late');

-- name: Promise: median days early
SELECT -days_vs_estimate AS median_days_early
FROM order_facts
WHERE days_vs_estimate IS NOT NULL
ORDER BY days_vs_estimate
LIMIT 1 OFFSET (SELECT COUNT(*) / 2 FROM order_facts WHERE days_vs_estimate IS NOT NULL);

-- name: Promise: late share and promised days by month of purchase
SELECT SUBSTR(order_purchase_timestamp, 1, 7) AS month,
       ROUND(100.0 * SUM(delivery = 'Late') / COUNT(*), 1) AS late_pct,
       ROUND(AVG(promised_days), 1) AS promised_days
FROM order_facts
WHERE delivery IN ('On time', 'Late')
GROUP BY month
ORDER BY month;

-- name: Reviews: 1-2 star share and average score, on time against late
SELECT f.delivery,
       COUNT(*) AS reviews,
       ROUND(100.0 * SUM(r.review_score <= 2) / COUNT(*), 2) AS low_score_pct,
       ROUND(AVG(r.review_score), 2) AS average_score
FROM reviews r
JOIN order_facts f ON f.order_id = r.order_id
WHERE f.delivery IN ('On time', 'Late')
GROUP BY f.delivery;

-- name: Reviews: the review cliff, by days against the estimate
SELECT CASE
           WHEN f.days_vs_estimate <= -15 THEN '1  15+ days early'
           WHEN f.days_vs_estimate <= -8 THEN '2  8-14 days early'
           WHEN f.days_vs_estimate <= -1 THEN '3  1-7 days early'
           WHEN f.days_vs_estimate = 0 THEN '4  On the day'
           WHEN f.days_vs_estimate <= 3 THEN '5  1-3 days late'
           WHEN f.days_vs_estimate <= 7 THEN '6  4-7 days late'
           WHEN f.days_vs_estimate <= 14 THEN '7  8-14 days late'
           ELSE '8  15+ days late' END AS days_band,
       COUNT(*) AS reviews,
       ROUND(100.0 * SUM(r.review_score <= 2) / COUNT(*), 1) AS low_score_pct,
       ROUND(AVG(r.review_score), 2) AS average_score
FROM reviews r
JOIN order_facts f ON f.order_id = r.order_id
WHERE f.days_vs_estimate IS NOT NULL
GROUP BY days_band
ORDER BY days_band;

-- name: Reviews: 1-2 star share by type of order
SELECT f.basket,
       COUNT(*) AS reviews,
       ROUND(100.0 * SUM(r.review_score <= 2) / COUNT(*), 1) AS low_score_pct
FROM reviews r
JOIN order_facts f ON f.order_id = r.order_id
WHERE f.basket IS NOT NULL
GROUP BY f.basket
ORDER BY low_score_pct;

-- name: Sellers: late share by seller handover
SELECT handover,
       COUNT(*) AS delivered,
       SUM(delivery = 'Late') AS late,
       ROUND(100.0 * SUM(delivery = 'Late') / COUNT(*), 1) AS late_pct
FROM order_facts
WHERE delivery IN ('On time', 'Late') AND handover IS NOT NULL
GROUP BY handover;

-- name: Sellers: share of late orders that began with a missed handover
SELECT ROUND(100.0 * SUM(handover = 'Seller missed deadline') / COUNT(*), 1) AS missed_handover_share_pct
FROM order_facts
WHERE delivery = 'Late' AND handover IS NOT NULL;

-- name: Sellers: share of item sales made by the top 10% of sellers
-- A seller is in the top 10% when ROUNDUP(rank / sellers * 100) <= 10, as in the report.
WITH ranked AS (
    SELECT s.seller_id, COALESCE(SUM(i.price), 0) AS sales,
           ROW_NUMBER() OVER (ORDER BY COALESCE(SUM(i.price), 0) DESC, s.seller_id) AS sales_rank
    FROM sellers s
    LEFT JOIN items i ON i.seller_id = s.seller_id
    GROUP BY s.seller_id)
SELECT COUNT(*) AS sellers,
       ROUND(100.0 * SUM(CASE WHEN sales_rank * 100.0 / (SELECT COUNT(*) FROM ranked) <= 10 THEN sales END)
             / SUM(sales), 1) AS top_10_pct_share
FROM ranked;

-- name: Sellers: sellers with 50 or more orders
SELECT COUNT(*) AS sellers_with_50_plus_orders
FROM (SELECT seller_id FROM items GROUP BY seller_id HAVING COUNT(DISTINCT order_id) >= 50);

-- name: Distance: freight as a share of item price, by customer state
SELECT f.customer_state AS state,
       ROUND(100.0 * SUM(f.freight) / SUM(f.item_sales), 1) AS freight_pct
FROM order_facts f
WHERE f.item_sales IS NOT NULL
GROUP BY state
ORDER BY freight_pct DESC;

-- name: Customers: repeat customers
SELECT COUNT(*) AS customers,
       SUM(orders > 1) AS repeat_customers,
       ROUND(100.0 * SUM(orders > 1) / COUNT(*), 2) AS repeat_pct
FROM (SELECT customer_unique_id, COUNT(*) AS orders FROM order_facts GROUP BY customer_unique_id);

-- name: Customers: came back, by the lowest review on their first order
SELECT CASE WHEN lowest_score <= 2 THEN '1-2 stars'
            WHEN lowest_score = 3 THEN '3 stars'
            ELSE '4-5 stars' END AS first_review,
       COUNT(*) AS first_orders,
       ROUND(100.0 * SUM(customer_orders > 1) / COUNT(*), 1) AS came_back_pct
FROM order_facts
WHERE order_number = 1 AND lowest_score IS NOT NULL
GROUP BY first_review;

-- name: Customers: share of unique customers by customer state, top 10
SELECT customer_state AS state,
       COUNT(DISTINCT customer_unique_id) AS customers,
       ROUND(100.0 * COUNT(DISTINCT customer_unique_id)
             / (SELECT COUNT(DISTINCT customer_unique_id) FROM customers), 1) AS share_pct
FROM customers
GROUP BY state
ORDER BY customers DESC
LIMIT 10;

-- name: What to fix: late orders and 1-2 star reviews avoided if every missed handover were fixed
WITH h AS (
    SELECT SUM(handover = 'Seller missed deadline') AS missed,
           1.0 * SUM(handover = 'Seller missed deadline' AND delivery = 'Late')
               / SUM(handover = 'Seller missed deadline') AS late_missed,
           1.0 * SUM(handover = 'Seller on time' AND delivery = 'Late')
               / SUM(handover = 'Seller on time') AS late_met
    FROM order_facts
    WHERE delivery IN ('On time', 'Late') AND handover IS NOT NULL),
s AS (
    SELECT 1.0 * SUM(r.review_score <= 2 AND f.delivery = 'Late') / SUM(f.delivery = 'Late') AS low_late,
           1.0 * SUM(r.review_score <= 2 AND f.delivery = 'On time') / SUM(f.delivery = 'On time') AS low_on_time
    FROM reviews r
    JOIN order_facts f ON f.order_id = r.order_id)
SELECT h.missed AS missed_handover_orders,
       ROUND(h.missed * (h.late_missed - h.late_met)) AS late_orders_avoided,
       ROUND(h.missed * (h.late_missed - h.late_met) * (s.low_late - s.low_on_time)) AS low_reviews_avoided
FROM h, s;
