# Data model and measures

## Tables and relationships

Seven tables, loaded from the Kaggle CSV files. The geolocation and payments files aren't used.

| From (many) | To (one) | Key |
| --- | --- | --- |
| Reviews | Orders | order_id |
| Items | Orders | order_id |
| Orders | Customers | customer_id |
| Items | Products | product_id |
| Items | Sellers | seller_id |
| Products | Categories (translation) | product_category_name |

Items and reviews stay in their own tables. Merging them into the orders table would count an order more than once when it has several items or reviews.

Columns the report doesn't use (review text, review and approval timestamps, carrier dates, shipping limit dates) were removed to keep the file small.

## Columns

| Column | Definition |
| --- | --- |
| `Orders[Delivery]` | Power Query column. "On time" if the order was delivered on or before the estimated date (dates only, times ignored), "Late" if after. Blank for orders that weren't delivered or have a date missing. |
| `Orders[Delivery group]` | `COALESCE(Orders[Delivery], IF(Orders[order_status] = "delivered", "Delivered, no date", "Not delivered"))` |
| `Orders[Purchase month]` | `DATE(YEAR(Orders[order_purchase_timestamp]), MONTH(Orders[order_purchase_timestamp]), 1)` |
| `Reviews[Score group]` | `SWITCH(TRUE(), Reviews[review_score] <= 2, "Negative (1-2)", Reviews[review_score] = 3, "Neutral (3)", "Positive (4-5)")` |
| `Products[Category]` | English category name, then the Portuguese name, then "Unknown", so no product shows as blank. |

## Measures

```dax
Item sales = SUM(Items[price])

Orders count = COUNTROWS(Orders)

On-time % =
DIVIDE(
    CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Delivery] = "On time")),
    CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Delivery] IN {"On time", "Late"}))
)

Late orders = CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Delivery] = "Late"))

Late % =
DIVIDE(
    [Late orders],
    CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Delivery] IN {"On time", "Late"}))
)

Reviews count = COUNTROWS(Reviews)

Low scores = CALCULATE(COUNTROWS(Reviews), Reviews[review_score] <= 2)

Low score % = DIVIDE([Low scores], [Reviews count])

Customers (unique) = DISTINCTCOUNT(Customers[customer_unique_id])

Repeat customer % =
DIVIDE(
    COUNTROWS(
        FILTER(VALUES(Customers[customer_unique_id]), CALCULATE(COUNTROWS(Orders)) > 1)
    ),
    [Customers (unique)]
)

Share of item sales = DIVIDE([Item sales], CALCULATE([Item sales], REMOVEFILTERS(Sellers)))

Share of customers =
DIVIDE([Customers (unique)], CALCULATE([Customers (unique)], REMOVEFILTERS(Customers)))
```

`KEEPFILTERS` matters in the delivery measures. Without it, a chart split by delivery group would replace the group filter instead of combining with it, and every bar would show the same value.

## Theme

[olist-theme.json](olist-theme.json) sets the colours, fonts, white visual backgrounds and light grey page background. To reuse it, open the Themes menu in Power BI Desktop and choose **Browse for themes**.
