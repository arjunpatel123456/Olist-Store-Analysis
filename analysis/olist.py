"""Load the public Olist CSV files and build the tables the analysis uses.

Every rule here matches the Power BI model, so the notebook and the report
give the same figures. Rules that need care:

- Dates: delivery comparisons use calendar dates only, so an order delivered
  any time on its estimated date counts as on time.
- Distance: each postcode prefix gets the average position of its geolocation
  rows (points outside Brazil are dropped). An order's distance is the longest
  straight-line distance from the customer to any of its sellers.
- Reviews: review-level figures count review rows, as Power BI does.
"""

from pathlib import Path

import numpy as np
import pandas as pd

FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "categories": "product_category_name_translation.csv",
    "payments": "olist_order_payments_dataset.csv",
    "geolocation": "olist_geolocation_dataset.csv",
}

# Brazil's bounding box, used to drop geolocation points that are clearly wrong.
LAT_RANGE = (-34.0, 5.5)
LNG_RANGE = (-74.0, -34.0)

DAYS_BANDS = [  # (label, lowest days vs estimate, highest)
    ("15+ days early", -999, -15),
    ("8-14 days early", -14, -8),
    ("1-7 days early", -7, -1),
    ("On the day", 0, 0),
    ("1-3 days late", 1, 3),
    ("4-7 days late", 4, 7),
    ("8-14 days late", 8, 14),
    ("15+ days late", 15, 999),
]
DISTANCE_BANDS = [("Under 100 km", 0, 100), ("100-499 km", 100, 500), ("500-999 km", 500, 1000),
                  ("1,000-1,999 km", 1000, 2000), ("2,000 km and over", 2000, 99999)]

# Complaint themes for 1-2 star reviews with a comment. The first theme whose
# words appear wins, so "still not received, past the deadline" is "Not received".
# Words are matched on lower-case text with accents removed.
THEMES = [
    ("Not received", ["nao receb", "nao chegou", "nao foi entregue", "nao entreg", "ainda nao", "nunca chegou",
                      "nao recebi", "aguardando"]),
    ("Late", ["atras", "demor", "prazo"]),
    ("Wrong or missing item", ["errad", "diferente", "outro produto", "faltou", "falta", "faltando", "incomplet",
                               "veio so", "veio apenas", "nao veio", "somente um", "apenas um", "apenas 1"]),
    ("Damaged or faulty", ["defeit", "quebrad", "danific", "nao funciona", "parou de funcionar", "estragad",
                           "avariad", "amassad", "riscad"]),
    ("Poor quality", ["qualidade", "material", "fraco", "fragil", "pessimo produto", "nao gostei"]),
    ("Refunds and contact", ["devol", "reembols", "estorno", "dinheiro", "atendimento", "contato", "resposta",
                             "cancel", "troca"]),
]


ACCENTS = str.maketrans("áàâãäéèêëíìîïóòôõöúùûüç", "aaaaaeeeeiiiiooooouuuuc")


def plain(text):
    """Lower case without Portuguese accents, so 'Não recebi' matches 'nao receb'.
    Power BI uses the same letter-by-letter replacements."""
    return str(text).lower().translate(ACCENTS)


def theme(message):
    text = plain(message)
    for name, words in THEMES:
        if any(w in text for w in words):
            return name
    return "Other"


def band(value, bands):
    if pd.isna(value):
        return None
    for label, low, high in bands:
        if low <= value <= high if bands is DAYS_BANDS else low <= value < high:
            return label
    return None


def haversine_km(lat1, lng1, lat2, lng2):
    lat1, lng1, lat2, lng2 = map(np.radians, (lat1, lng1, lat2, lng2))
    a = np.sin((lat2 - lat1) / 2) ** 2 + np.cos(lat1) * np.cos(lat2) * np.sin((lng2 - lng1) / 2) ** 2
    return 6371 * 2 * np.arcsin(np.sqrt(a))


def load(folder):
    folder = Path(folder)
    missing = [n for n in FILES.values() if not (folder / n).exists()]
    if missing:
        raise FileNotFoundError(f"Missing in {folder}: {', '.join(missing)}")
    t = {k: pd.read_csv(folder / n, dtype=str, keep_default_na=False) for k, n in FILES.items()}

    for c in ["price", "freight_value"]:
        t["items"][c] = t["items"][c].astype(float)
    t["items"]["shipping_limit_date"] = pd.to_datetime(t["items"]["shipping_limit_date"])
    t["reviews"]["review_score"] = t["reviews"]["review_score"].astype(int)
    t["payments"]["payment_value"] = t["payments"]["payment_value"].astype(float)
    t["payments"]["payment_installments"] = t["payments"]["payment_installments"].astype(int)
    for c in ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
              "order_delivered_customer_date", "order_estimated_delivery_date"]:
        t["orders"][c] = pd.to_datetime(t["orders"][c].replace("", None))

    g = t["geolocation"]
    g = g.assign(lat=g["geolocation_lat"].astype(float), lng=g["geolocation_lng"].astype(float))
    g = g[g.lat.between(*LAT_RANGE) & g.lng.between(*LNG_RANGE)]
    t["zip"] = g.groupby("geolocation_zip_code_prefix")[["lat", "lng"]].mean()
    return t


def order_table(t):
    """One row per order with every feature the report uses."""
    o = t["orders"].merge(t["customers"], on="customer_id", how="left")
    purchase_day = o.order_purchase_timestamp.dt.normalize()
    delivered_day = o.order_delivered_customer_date.dt.normalize()
    estimated_day = o.order_estimated_delivery_date.dt.normalize()

    has_dates = (o.order_status == "delivered") & delivered_day.notna() & estimated_day.notna()
    o["days_vs_estimate"] = ((delivered_day - estimated_day).dt.days).where(has_dates)
    o["delivery"] = np.select(
        [o.order_status != "delivered", ~has_dates, o.days_vs_estimate <= 0],
        ["Not delivered", "Delivered, no date", "On time"], "Late")
    o["promised_days"] = (estimated_day - purchase_day).dt.days.where(has_dates)
    o["actual_days"] = (delivered_day - purchase_day).dt.days.where(has_dates)
    o["days_band"] = o.days_vs_estimate.map(lambda v: band(v, DAYS_BANDS))
    o["purchase_month"] = o.order_purchase_timestamp.dt.to_period("M").dt.to_timestamp()
    o["weekday"] = o.order_purchase_timestamp.dt.day_name()
    o["hour"] = o.order_purchase_timestamp.dt.hour

    items = t["items"].merge(t["sellers"], on="seller_id", how="left")
    per_order = items.groupby("order_id").agg(
        items=("order_item_id", "size"), sellers=("seller_id", "nunique"),
        item_sales=("price", "sum"), freight=("freight_value", "sum"),
        shipping_limit=("shipping_limit_date", "max"))
    o = o.merge(per_order, on="order_id", how="left")
    o["basket"] = np.select([o.sellers > 1, o["items"] > 1, o["items"] == 1],
                            ["Several sellers", "One seller, several items", "Single item"], None)

    o["handover"] = np.select(
        [o.order_delivered_carrier_date.isna() | o.shipping_limit.isna(),
         o.order_delivered_carrier_date > o.shipping_limit],
        [None, "Seller missed deadline"], "Seller on time")

    # Distance: longest customer-to-seller distance in the order.
    z = t["zip"]
    cust = o[["order_id", "customer_zip_code_prefix"]].join(z, on="customer_zip_code_prefix")
    sell = items[["order_id", "seller_zip_code_prefix"]].join(z, on="seller_zip_code_prefix")
    pairs = sell.merge(cust, on="order_id", suffixes=("_s", "_c"))
    pairs["km"] = haversine_km(pairs.lat_c, pairs.lng_c, pairs.lat_s, pairs.lng_s)
    o = o.merge(pairs.groupby("order_id").km.max().rename("distance_km"), on="order_id", how="left")
    o["distance_band"] = o.distance_km.map(lambda v: band(v, DISTANCE_BANDS))

    same = items.merge(o[["order_id", "customer_state"]], on="order_id")
    same = (same.seller_state == same.customer_state).groupby(same.order_id).all()
    o = o.merge(same.rename("same_state"), on="order_id", how="left")

    # Customers (people, by customer_unique_id): order count and which order came first.
    o = o.sort_values(["customer_unique_id", "order_purchase_timestamp", "order_id"])
    o["order_number"] = o.groupby("customer_unique_id").cumcount() + 1
    o["customer_orders"] = o.groupby("customer_unique_id").order_id.transform("size")

    pay = t["payments"].groupby("order_id").agg(paid=("payment_value", "sum"),
                                               instalments=("payment_installments", "max"))
    o = o.merge(pay, on="order_id", how="left")
    return o.sort_values("order_purchase_timestamp").reset_index(drop=True)


def review_table(t, orders):
    """One row per review, with the order's features attached."""
    r = t["reviews"].merge(orders, on="order_id", how="left")
    r["low"] = r.review_score <= 2
    has_text = r.review_comment_message.str.strip() != ""
    r["theme"] = np.where(r.low & has_text, r.review_comment_message.map(theme), None)
    return r
