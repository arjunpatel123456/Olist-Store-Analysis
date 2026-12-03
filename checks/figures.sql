-- Reproduces the figures in the Power BI report from the public Olist CSV files.
-- run_checks.py loads the files and builds order_delivery (orders plus a delivery group).
-- Each query starts with a "-- name:" line, which run_checks.py prints as a heading.

-- name: Sales page: item sales and orders
-- Item sales = sum of item prices in R$, excluding freight, for every order status.
SELECT ROUND(SUM(price), 2) AS item_sales,
       (SELECT COUNT(*) FROM orders) AS orders
FROM items;

-- name: Sales page: item sales by purchase month
SELECT SUBSTR(o.order_purchase_timestamp, 1, 7) AS month,
       ROUND(SUM(i.price), 2) AS item_sales
FROM items i
JOIN orders o ON o.order_id = i.order_id
GROUP BY month
ORDER BY month;

-- name: Sales page: top 10 product categories by item sales
-- Uses the English category name, then the Portuguese one, then 'Unknown'.
SELECT COALESCE(t.product_category_name_english, NULLIF(p.product_category_name, ''), 'Unknown') AS category,
       ROUND(SUM(i.price), 2) AS item_sales,
       ROUND(100.0 * SUM(i.price) / (SELECT SUM(price) FROM items), 2) AS share_pct
FROM items i
JOIN products p ON p.product_id = i.product_id
LEFT JOIN category_names t ON t.product_category_name = p.product_category_name
GROUP BY category
ORDER BY item_sales DESC
LIMIT 10;

-- name: Delivery page: on-time share and late orders
-- Counts delivered orders that have both a delivery date and an estimated date.
SELECT SUM(delivery = 'On time') AS on_time,
       SUM(delivery = 'Late') AS late,
       ROUND(100.0 * SUM(delivery = 'On time') / SUM(delivery IN ('On time', 'Late')), 2) AS on_time_pct
FROM order_delivery;

-- name: Delivery page: on-time share by purchase month
SELECT SUBSTR(order_purchase_timestamp, 1, 7) AS month,
       SUM(delivery IN ('On time', 'Late')) AS delivered_with_dates,
       ROUND(100.0 * SUM(delivery = 'On time') / SUM(delivery IN ('On time', 'Late')), 2) AS on_time_pct
FROM order_delivery
WHERE delivery IN ('On time', 'Late')
GROUP BY month
ORDER BY month;

-- name: Delivery page: late share by customer state
SELECT c.customer_state AS state,
       SUM(d.delivery = 'Late') AS late,
       COUNT(*) AS delivered_with_dates,
       ROUND(100.0 * SUM(d.delivery = 'Late') / COUNT(*), 2) AS late_pct
FROM order_delivery d
JOIN customers c ON c.customer_id = d.customer_id
WHERE d.delivery IN ('On time', 'Late')
GROUP BY state
ORDER BY late_pct DESC;

-- name: Reviews page: low scores (1 or 2 stars) overall
SELECT COUNT(*) AS reviews,
       SUM(review_score <= 2) AS low_scores,
       ROUND(100.0 * SUM(review_score <= 2) / COUNT(*), 2) AS low_score_pct
FROM reviews;

-- name: Reviews page: low scores by delivery group
-- share_of_low_pct is each group's share of all low scores.
SELECT d.delivery,
       COUNT(*) AS reviews,
       SUM(r.review_score <= 2) AS low_scores,
       ROUND(100.0 * SUM(r.review_score <= 2) / COUNT(*), 2) AS low_score_pct,
       ROUND(100.0 * SUM(r.review_score <= 2) / (SELECT SUM(review_score <= 2) FROM reviews), 2) AS share_of_low_pct,
       ROUND(100.0 * COUNT(*) / (SELECT COUNT(*) FROM reviews), 2) AS share_of_reviews_pct
FROM reviews r
JOIN order_delivery d ON d.order_id = r.order_id
GROUP BY d.delivery
ORDER BY low_score_pct DESC;

-- name: Reviews page: score groups by review year
-- 4-5 positive, 3 neutral, 1-2 negative. 2016 and 2018 are part years.
SELECT SUBSTR(review_creation_date, 1, 4) AS year,
       COUNT(*) AS reviews,
       ROUND(100.0 * SUM(review_score >= 4) / COUNT(*), 2) AS positive_pct,
       ROUND(100.0 * SUM(review_score = 3) / COUNT(*), 2) AS neutral_pct,
       ROUND(100.0 * SUM(review_score <= 2) / COUNT(*), 2) AS negative_pct
FROM reviews
GROUP BY year
ORDER BY year;

-- name: Customers and sellers page: unique and repeat customers
SELECT COUNT(*) AS customers,
       SUM(orders > 1) AS repeat_customers,
       ROUND(100.0 * SUM(orders > 1) / COUNT(*), 2) AS repeat_pct,
       (SELECT COUNT(*) FROM sellers) AS sellers
FROM (SELECT c.customer_unique_id, COUNT(*) AS orders
      FROM orders o
      JOIN customers c ON c.customer_id = o.customer_id
      GROUP BY c.customer_unique_id);

-- name: Customers and sellers page: share of unique customers by customer state
SELECT customer_state AS state,
       COUNT(DISTINCT customer_unique_id) AS customers,
       ROUND(100.0 * COUNT(DISTINCT customer_unique_id)
             / (SELECT COUNT(DISTINCT customer_unique_id) FROM customers), 2) AS share_pct
FROM customers
GROUP BY state
ORDER BY customers DESC;

-- name: Customers and sellers page: share of item sales by seller state, top 10
SELECT s.seller_state AS state,
       ROUND(SUM(i.price), 2) AS item_sales,
       ROUND(100.0 * SUM(i.price) / (SELECT SUM(price) FROM items), 2) AS share_pct
FROM items i
JOIN sellers s ON s.seller_id = i.seller_id
GROUP BY state
ORDER BY item_sales DESC
LIMIT 10;
