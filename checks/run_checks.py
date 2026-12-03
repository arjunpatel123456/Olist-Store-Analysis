"""Load the public Olist CSV files into SQLite and run every query in figures.sql.

Usage: python checks/run_checks.py path/to/folder-with-the-csv-files
Needs Python 3.10 or later and nothing else.

Each query reproduces a figure shown in the Power BI report, so the report can be
checked against the raw data without opening Power BI.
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
}
NUMBERS = {"review_score": "INTEGER", "price": "REAL", "freight_value": "REAL"}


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
