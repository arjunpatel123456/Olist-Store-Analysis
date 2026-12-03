# Olist Store Analysis

A four-page Power BI report on sales, delivery, reviews, customers and sellers for Olist, a Brazilian online marketplace. It uses Olist's [public dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) of about 100,000 anonymised orders from September 2016 to August 2018.

![Sales page](images/1-sales.png)

## Findings

| Page | Finding |
| --- | --- |
| Sales | Item sales grew through 2017, peaked in November 2017 at R$1.01m, then held at about R$0.9m a month in 2018. The ten largest of 73 product categories made up 62% of item sales. |
| Delivery | 93.23% of delivered orders arrived by the estimated date. The late rate ranged from 2.76% in Amazonas to 21.41% in Alagoas. |
| Reviews | 62% of reviews for late orders gave 1 or 2 stars, against 9% for on-time orders. But late orders were only 27% of all low scores: more than half came from orders that arrived on time. |
| Customers and sellers | Only 3.12% of customers ordered more than once. São Paulo state had 42% of customers and its sellers made 64% of item sales. |

These are patterns in the data, not proven causes. Late delivery goes with low scores, but this data can't show that it causes them.

## What I'd recommend

1. **Fix late deliveries in the worst states first.** They're a small share of orders with a very high share of low scores.
2. **Don't stop at delivery.** Most low scores came from on-time orders, so product and seller quality need checking too.
3. **Work on repeat purchases.** With only 3% of customers coming back, growth depends almost entirely on new customers.

## The four pages

| Page | Question | Screenshot |
| --- | --- | --- |
| Sales | What sells, and when? | [Sales](images/1-sales.png) |
| Delivery | Are orders on time, and where are they late? | [Delivery](images/2-delivery.png) |
| Reviews | What goes with low review scores? | [Reviews](images/3-reviews.png) |
| Customers and sellers | Where are customers and sellers, and do customers come back? | [Customers and sellers](images/4-customers-sellers.png) |

All four pages are also in [Olist Store Analysis.pdf](Olist%20Store%20Analysis.pdf).

## What's in this repository

| File | What it is |
| --- | --- |
| [Olist Store Analysis.pbix](Olist%20Store%20Analysis.pbix) | The report. Open it in [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop) (free, Windows). The data is already loaded. |
| [Olist Store Analysis.pdf](Olist%20Store%20Analysis.pdf) | All four pages, for viewing without Power BI. |
| [images/](images) | One PNG per page. |
| [model/measures.md](model/measures.md) | Tables, relationships, calculated columns and every DAX measure. |
| [model/olist-theme.json](model/olist-theme.json) | The report theme. |
| [checks/](checks) | A Python script and SQL queries that rebuild every figure in the report from the raw CSV files. |

## Definitions

- **Item sales:** the sum of item prices in Brazilian reais (R$), excluding freight, for every order status.
- **On time:** delivered on or before the estimated delivery date. Only delivered orders with both dates count.
- **Low score:** a review of 1 or 2 stars.
- **Customers:** unique customer IDs (`customer_unique_id`). A repeat customer placed two or more orders.
- 2016 and 2018 are part years. The monthly charts start in January 2017, because 2016 has only 329 orders.

## Checking the figures

Every figure in the report was checked against the raw data with [checks/run_checks.py](checks/run_checks.py), and they all match. To run it yourself:

1. Download the dataset from [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and unzip it into one folder.
2. Run this with Python 3.10 or later. Nothing else needs installing.

```bash
python checks/run_checks.py path/to/the/folder
```

The queries are in [checks/figures.sql](checks/figures.sql), one for each chart or card.

## How this was made

I built the original Olist analysis and dashboards in 2024 on the Generation UK & Ireland Data Analytics Bootcamp. Those reports lived in the bootcamp's Power BI workspace, which I can no longer open, so in December 2026 I had the report rebuilt as the single file in this repository.

The rebuild was AI-assisted. Claude, Anthropic's AI assistant, built the data model, measures and pages in Power BI Desktop to my brief and wrote the checks. I set the questions, reviewed the pages and approved the findings.

The rebuild also corrected two claims from the 2024 version:

| 2024 version | Rebuild |
| --- | --- |
| An 85% delivery success rate | 93.23% of delivered orders with both dates arrived on time. The 85% figure couldn't be reproduced. |
| Late delivery caused most negative reviews | Late orders were far more likely to get a low score, but they were only 27% of low scores, and the data can't prove cause. |

## Data and licence

The data belongs to Olist and is published on Kaggle under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The `.pbix` file contains a copy of that data, so this repository is shared under the same licence, for non-commercial use with credit to Olist. The raw CSV files aren't included.

## Limits

- Review text isn't analysed. Scores are grouped by star rating only.
- Payments aren't used. They include freight and other charges, so they total more than item sales (R$16.0m against R$13.6m).
- Customer location is the state on the customer record. 39 customers appear in two states and count in both, so the state shares add up to slightly more than 100%.
