"""Write olist_deep_dive.ipynb from the cells below, then run it so the saved
notebook includes every table and chart.

Usage: python analysis/build_notebook.py path/to/folder-with-the-csv-files
"""

import sys
from pathlib import Path

import nbformat
from nbconvert.preprocessors import ExecutePreprocessor

HERE = Path(__file__).parent
cells = []


def md(text):
    cells.append(nbformat.v4.new_markdown_cell(text.strip()))


def code(text):
    cells.append(nbformat.v4.new_code_cell(text.strip()))


md("""
# Olist deep dive: where the marketplace loses customers

This notebook is the analysis behind the Power BI report in this repository. It follows an order from
checkout to review and asks where things go wrong. Every figure in the report can be traced to a cell here.

The data is Olist's [public dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce):
about 100,000 anonymised orders from a Brazilian marketplace, September 2016 to August 2018.
The loading rules (dates, distances, complaint themes) are in [olist.py](olist.py).
""")

code("""
import os
from pathlib import Path

import matplotlib.pyplot as plt
import matplotlib.ticker as mtick
import pandas as pd

import olist

# Folder holding the nine Kaggle CSV files. build_notebook.py sets OLIST_DATA.
DATA = Path(os.environ.get("OLIST_DATA", "../data"))

t = olist.load(DATA)
orders = olist.order_table(t)
reviews = olist.review_table(t, orders)
delivered = orders[orders.delivery.isin(["On time", "Late"])]   # delivered, with both dates

INK, BLUE, TEAL, CORAL, AMBER, GREY = "#172033", "#2F5D8C", "#2A9D8F", "#E4572E", "#F3A712", "#8D99AE"
plt.rcParams.update({
    "figure.figsize": (10, 4), "figure.dpi": 110, "axes.spines.top": False, "axes.spines.right": False,
    "axes.edgecolor": GREY, "axes.labelcolor": INK, "xtick.color": INK, "ytick.color": INK,
    "axes.titleweight": "bold", "axes.titlesize": 12, "axes.titlelocation": "left", "font.size": 10,
})
pct = mtick.PercentFormatter(1.0, decimals=0)
pd.set_option("display.float_format", "{:,.2f}".format)

print(f"{len(orders):,} orders, {len(t['items']):,} items, {len(reviews):,} reviews, "
      f"{orders.customer_unique_id.nunique():,} customers, {len(t['sellers']):,} sellers")
""")

md("## 1. Growth, and the Black Friday spike")

code("""
monthly = (orders[orders.purchase_month.between("2017-01-01", "2018-08-01")]
           .groupby("purchase_month").agg(orders=("order_id", "size"), item_sales=("item_sales", "sum")))
daily = orders.groupby(orders.order_purchase_timestamp.dt.date).size()
peak_day, peak = daily.idxmax(), daily.max()
nov_avg = daily[pd.to_datetime(daily.index).strftime("%Y-%m") == "2017-11"].mean()

fig, ax = plt.subplots()
ax.fill_between(monthly.index, monthly.item_sales / 1e6, color=BLUE, alpha=.15)
ax.plot(monthly.index, monthly.item_sales / 1e6, color=BLUE, lw=2)
ax.annotate("Black Friday,\\nNov 2017", xy=(pd.Timestamp("2017-11-01"), monthly.item_sales.max() / 1e6),
            xytext=(-110, -10), textcoords="offset points", arrowprops=dict(arrowstyle="-", color=GREY))
ax.set_title("Item sales by month, R$ millions")
plt.show()
print(f"Busiest day: {peak_day} with {peak:,} orders, {peak / nov_avg:.1f}x the November 2017 daily average.")
""")

code("""
week = (orders.assign(day=orders.order_purchase_timestamp.dt.day_of_week)
        .pivot_table(index="day", columns="hour", values="order_id", aggfunc="size"))
fig, ax = plt.subplots(figsize=(10, 3))
ax.imshow(week, cmap="Blues", aspect="auto")
ax.set_yticks(range(7), ["Mon", "Tue", "Wed", "Thu", "Fri", "Sat", "Sun"])
ax.set_xticks(range(0, 24, 2))
ax.set_title("Orders by weekday and hour of purchase")
ax.spines[:].set_visible(False)
plt.show()
""")

code("""
cards = t["payments"].query("payment_type == 'credit_card'")
print(f"{cards.payment_installments.gt(1).mean():.0%} of card payments were split into instalments; "
      f"the average was {cards.payment_installments.mean():.1f} instalments.")
cards.assign(band=pd.cut(cards.payment_installments, [0, 1, 3, 6, 9, 24], labels=["1", "2-3", "4-6", "7-9", "10+"]))\\
     .groupby("band", observed=True).payment_value.agg(["size", "mean"])\\
     .rename(columns={"size": "payments", "mean": "average payment (R$)"})
""")

md("""
## 2. The delivery promise

Olist shows every customer an estimated delivery date. How does it compare with what happened?
""")

code("""
print(f"Promised: {delivered.promised_days.mean():.1f} days on average. "
      f"Actual: {delivered.actual_days.mean():.1f} days. "
      f"Median order arrived {-delivered.days_vs_estimate.median():.0f} days before its estimated date.")

m = delivered[delivered.purchase_month >= "2017-01-01"].groupby("purchase_month")
promise = m[["promised_days", "actual_days"]].mean()
fig, ax = plt.subplots()
ax.plot(promise.index, promise.promised_days, color=GREY, lw=2, label="Promised")
ax.plot(promise.index, promise.actual_days, color=BLUE, lw=2, label="Actual")
ax.fill_between(promise.index, promise.actual_days, promise.promised_days, color=TEAL, alpha=.12)
ax.set_title("Average days from purchase to delivery, by purchase month")
ax.legend(frameon=False)
plt.show()
""")

code("""
late_by_month = m.delivery.apply(lambda s: (s == "Late").mean())
fig, ax = plt.subplots(figsize=(10, 3))
ax.bar(late_by_month.index, late_by_month, width=20,
       color=[CORAL if v > .1 else GREY for v in late_by_month])
ax.yaxis.set_major_formatter(pct)
ax.set_title("Late deliveries by purchase month: the system broke twice")
plt.show()
late_by_month.rename("late share").to_frame().T.style.format("{:.1%}")
""")

md("""
## 3. The review cliff

Early or on-time orders get roughly the same reviews however early they are. Lateness changes everything,
even by a day or two.
""")

code("""
order = [b[0] for b in olist.DAYS_BANDS]
cliff = (reviews[reviews.delivery.isin(["On time", "Late"])]
         .groupby("days_band").agg(reviews=("low", "size"), low_share=("low", "mean"),
                                   average_score=("review_score", "mean")).reindex(order))
fig, ax = plt.subplots()
ax.bar(cliff.index, cliff.low_share, color=[TEAL] * 4 + [CORAL] * 4)
ax.yaxis.set_major_formatter(pct)
ax.set_title("Share of reviews with 1 or 2 stars, by delivery against the estimate")
plt.xticks(rotation=20, ha="right")
plt.show()
cliff
""")

md("## 4. Seller or courier?")

code("""
handover = delivered.groupby("handover").delivery.apply(lambda s: (s == "Late").mean())
missed_share = (delivered.handover == "Seller missed deadline").mean()
print(f"Sellers missed Olist's deadline to hand the parcel to the courier on {missed_share:.1%} of delivered orders.")
print(f"Late rate when the seller missed it: {handover['Seller missed deadline']:.1%}; "
      f"when the seller met it: {handover['Seller on time']:.1%}.")
late = delivered[delivered.delivery == "Late"]
print(f"Of all late orders, {(late.handover == 'Seller missed deadline').mean():.0%} started with a missed handover.")
""")

code("""
basket = reviews.groupby("basket").agg(reviews=("low", "size"), low_share=("low", "mean"),
                                       average_score=("review_score", "mean"))
basket.reindex(["Single item", "One seller, several items", "Several sellers"])
""")

md("""
Orders with items from several sellers arrive in separate parcels on separate days. Almost half of them
get a 1 or 2 star review.

### How concentrated are sellers?
""")

code("""
sellers = t["items"].groupby("seller_id").price.sum().sort_values(ascending=False)
cum = sellers.cumsum() / sellers.sum()
rank = (pd.Series(range(1, len(sellers) + 1), index=sellers.index) / len(sellers))
fig, ax = plt.subplots(figsize=(6, 4))
ax.plot(rank, cum, color=BLUE, lw=2)
ax.plot([0, 1], [0, 1], color=GREY, ls=":")
ax.xaxis.set_major_formatter(pct); ax.yaxis.set_major_formatter(pct)
ax.set_xlabel("Sellers, largest first"); ax.set_title("Cumulative share of item sales")
plt.show()
print(f"Top 10% of {len(sellers):,} sellers: {cum.iloc[int(len(sellers) * .1) - 1]:.1%} of item sales. "
      f"{(sellers < 1000).sum():,} sellers sold under R$1,000 in two years.")
""")

md("## 5. The cost of distance")

code("""
dist = (delivered.groupby("distance_band")
        .agg(orders=("order_id", "size"), average_days=("actual_days", "mean"),
             late_share=("delivery", lambda s: (s == "Late").mean()))
        .reindex([b[0] for b in olist.DISTANCE_BANDS]))
print(f"{orders.distance_km.isna().sum():,} orders have no distance because a postcode is missing from the geolocation file.")
dist
""")

code("""
freight = (t["items"].merge(t["orders"][["order_id", "customer_id"]], on="order_id")
           .merge(t["customers"][["customer_id", "customer_state"]], on="customer_id")
           .groupby("customer_state")[["freight_value", "price"]].sum())
freight = (freight.freight_value / freight.price).sort_values()
fig, ax = plt.subplots(figsize=(10, 3.5))
ax.bar(freight.index, freight, color=[CORAL if v > .2 else BLUE for v in freight])
ax.yaxis.set_major_formatter(pct)
ax.set_title("Freight as a share of item price, by customer state")
plt.show()
""")

md("## 6. Customers")

code("""
people = orders.groupby("customer_unique_id").size()
first = orders[orders.order_number == 1].merge(
    t["reviews"].groupby("order_id").review_score.min().rename("first_score"), on="order_id")
first["first_review"] = pd.cut(first.first_score, [0, 2, 3, 5], labels=["1-2 stars", "3 stars", "4-5 stars"])
came_back = first.groupby("first_review", observed=True).customer_orders.apply(lambda s: (s > 1).mean())
print(f"{(people > 1).mean():.2%} of {len(people):,} customers ordered more than once.")
came_back.rename("came back").to_frame().T.style.format("{:.2%}")
""")

md("""
A bad first experience doesn't make customers less likely to return, because almost nobody returns anyway.
Olist's low repeat rate looks structural (people buy one thing from a marketplace) rather than a reaction to service.

## 7. What 1 and 2 star reviews say

Reviews are in Portuguese. Each low review with a comment is given one theme by matching key words
(see `THEMES` in [olist.py](olist.py)). This is a simple rule-based method, so treat the shares as approximate.
""")

code("""
low = reviews[reviews.theme.notna()]
themes = pd.crosstab(low.theme, low.delivery.where(low.delivery.isin(["On time", "Late"]), "Not delivered or no date"),
                     normalize="columns")
order = ["Not received", "Late", "Wrong or missing item", "Damaged or faulty", "Poor quality",
         "Refunds and contact", "Other"]
print(f"{len(low):,} low reviews have a comment.")
themes.reindex(order).style.format("{:.0%}")
""")

md("""
For late orders, the complaint is mostly that the product hasn't arrived. For on-time orders, it's mostly the
wrong or missing item, which fits with orders split across sellers and parcels.

## 8. What if sellers met the handover deadline?

A rough estimate, assuming orders with a missed handover would be late as often as other orders if the seller
had met it, and that late orders avoided would get low reviews as often as on-time orders.
""")

code("""
missed = delivered[delivered.handover == "Seller missed deadline"]
late_avoided = len(missed) * (handover["Seller missed deadline"] - handover["Seller on time"])
low_late = reviews[reviews.delivery == "Late"].low.mean()
low_on_time = reviews[reviews.delivery == "On time"].low.mean()
print(f"About {late_avoided:,.0f} fewer late orders ({late_avoided / (delivered.delivery == 'Late').sum():.0%} of them), "
      f"and about {late_avoided * (low_late - low_on_time):,.0f} fewer 1-2 star reviews.")
""")

md("""
## Summary

| Finding | Figure |
| --- | --- |
| Promise vs reality | Promised about 24 days, delivered in about 12. The median order arrived 12 days early. |
| The review cliff | 9-12% low reviews when early or on time; 32% at 1-3 days late; 68% at 4-7 days late. |
| Seller handover | Missed deadlines: 21% late, against 5% when met. |
| Several sellers | 47% low reviews, against 13% for single-item orders. |
| Distance | 6 days and 4% late under 100 km; 21 days and 12% late over 2,000 km. |
| Customers | 3% came back, whatever their first review said. |
""")

nb = nbformat.v4.new_notebook(cells=cells, metadata={"kernelspec": {"name": "python3", "display_name": "Python 3"}})
if len(sys.argv) > 1:
    import os
    os.environ["OLIST_DATA"] = sys.argv[1]
ExecutePreprocessor(timeout=600, kernel_name="python3").preprocess(nb, {"metadata": {"path": str(HERE)}})
nbformat.write(nb, HERE / "olist_deep_dive.ipynb")
print("Wrote", HERE / "olist_deep_dive.ipynb")
