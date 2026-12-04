"""Load the public Olist CSV files into SQLite and run every query in figures.sql.

Usage: python checks/run_checks.py path/to/folder-with-the-csv-files
Needs Python 3.10 or later and nothing else.

Each query reproduces figures shown in the Power BI report, so the report can be
checked against the raw data without opening Power BI. Distances and complaint
themes are checked in the notebook instead (analysis/olist_deep_dive.ipynb).
"""

import csv
import sqlite3
import sys
from pathlib import Path

FILES = {
    "orders": "olist_orders_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "products": "olist_products_dataset.csv",
    "category_names": "product_category_name_translation.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
}
NUMBERS = {"review_score": "INTEGER", "price": "REAL", "freight_value": "REAL",
           "payment_installments": "INTEGER", "payment_value": "REAL"}


def load(db, table, path):
    with path.open(encoding="utf-8-sig", newline="") as source:
        rows = csv.reader(source)
        columns = next(rows)
        definition = ", ".join(f"{c} {NUMBERS.get(c, 'TEXT')}" for c in columns)
        db.execute(f"CREATE TABLE {table} ({definition})")
        db.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * len(columns))})", rows)


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    folder = Path(sys.argv[1])

    db = sqlite3.connect(":memory:")
    for table, name in FILES.items():
        if not (folder / name).exists():
            sys.exit(f"Can't find {name} in {folder}")
        load(db, table, folder / name)

    # delivery is 'On time' or 'Late' for delivered orders that have both dates,
    # 'Delivered, no date' for delivered orders missing a date, and 'Not delivered' for the rest.
    # On time means delivered on or before the estimated date (dates only, times ignored).
    db.execute("""
        CREATE TABLE order_delivery AS
        SELECT *, CASE
            WHEN order_status <> 'delivered' THEN 'Not delivered'
            WHEN order_delivered_customer_date = '' OR order_estimated_delivery_date = ''
                THEN 'Delivered, no date'
            WHEN DATE(order_delivered_customer_date) <= DATE(order_estimated_delivery_date)
                THEN 'On time'
            ELSE 'Late'
        END AS delivery
        FROM orders""")
    db.execute("CREATE UNIQUE INDEX one_row_per_order ON order_delivery (order_id)")

    # order_facts: one row per order with everything the newer pages use.
    db.execute("""
        CREATE TABLE order_facts AS
        WITH per_order AS (
            SELECT order_id, COUNT(*) AS items, COUNT(DISTINCT seller_id) AS sellers,
                   SUM(price) AS item_sales, SUM(freight_value) AS freight,
                   MAX(shipping_limit_date) AS shipping_limit
            FROM items GROUP BY order_id),
        lowest AS (
            SELECT order_id, MIN(review_score) AS lowest_score FROM reviews GROUP BY order_id)
        SELECT d.order_id, d.delivery, d.order_purchase_timestamp,
               c.customer_unique_id, c.customer_state,
               CASE WHEN d.delivery IN ('On time', 'Late') THEN
                   JULIANDAY(DATE(d.order_estimated_delivery_date)) - JULIANDAY(DATE(d.order_purchase_timestamp)) END
                   AS promised_days,
               CASE WHEN d.delivery IN ('On time', 'Late') THEN
                   JULIANDAY(DATE(d.order_delivered_customer_date)) - JULIANDAY(DATE(d.order_purchase_timestamp)) END
                   AS actual_days,
               CASE WHEN d.delivery IN ('On time', 'Late') THEN
                   JULIANDAY(DATE(d.order_delivered_customer_date)) - JULIANDAY(DATE(d.order_estimated_delivery_date)) END
                   AS days_vs_estimate,
               p.items, p.sellers, p.item_sales, p.freight,
               CASE WHEN p.sellers > 1 THEN 'Several sellers'
                    WHEN p.items > 1 THEN 'One seller, several items'
                    WHEN p.items = 1 THEN 'Single item' END AS basket,
               CASE WHEN d.order_delivered_carrier_date = '' OR p.shipping_limit IS NULL THEN NULL
                    WHEN d.order_delivered_carrier_date > p.shipping_limit THEN 'Seller missed deadline'
                    ELSE 'Seller on time' END AS handover,
               l.lowest_score,
               ROW_NUMBER() OVER (PARTITION BY c.customer_unique_id
                                  ORDER BY d.order_purchase_timestamp, d.order_id) AS order_number,
               COUNT(*) OVER (PARTITION BY c.customer_unique_id) AS customer_orders
        FROM order_delivery d
        JOIN customers c ON c.customer_id = d.customer_id
        LEFT JOIN per_order p ON p.order_id = d.order_id
        LEFT JOIN lowest l ON l.order_id = d.order_id""")
    db.execute("CREATE UNIQUE INDEX one_fact_per_order ON order_facts (order_id)")

    sql = Path(__file__).with_name("figures.sql").read_text(encoding="utf-8")
    for block in sql.split("-- name: ")[1:]:
        title, query = block.split("\n", 1)
        result = db.execute(query)
        print(f"\n{title}")
        print(" | ".join(column[0] for column in result.description))
        for row in result:
            print(" | ".join(str(value) for value in row))


if __name__ == "__main__":
    main()
