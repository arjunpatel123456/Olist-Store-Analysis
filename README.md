# Olist Store Analysis: from checkout to review

A nine-page Power BI report that follows an Olist order from checkout to review, and finds where the experience breaks. Olist is a Brazilian online marketplace. The data is Olist's [public dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) of about 100,000 anonymised orders, September 2016 to August 2018.

![Overview page](images/01-overview.png)

## The story in one paragraph

Olist promises delivery in about 24 days and usually delivers in about 12, so most orders arrive early, and reviews stay high. When an order is late, even by one to three days, the share of 1 or 2 star reviews triples. Late orders get 1 or 2 stars 62% of the time, against 9% when on time. Much of the lateness starts with sellers: when a seller misses the deadline to hand the parcel to the courier, the order is late 21% of the time, against 5%. Orders split across several sellers, and customers far from their seller, fare worst. Almost no customer comes back (3%), whatever their first review said.

## Findings

| Page | Finding |
| --- | --- |
| [Overview](images/01-overview.png) | R$13.6m of item sales, 99,441 orders, 96,096 customers. 93.2% of delivered orders arrived on time and the average review was 4.09 out of 5. |
| [Growth](images/02-growth.png) | Black Friday, 24 November 2017, brought 1,176 orders: 4.7 times the November daily average. Orders come mainly between 10:00 and 22:00. 67% of card payments were split into instalments. |
| [Promise](images/03-promise.png) | The average promise was 24.4 days and the average delivery 12.5 days. The typical order arrived 12 days early. Late deliveries spiked for orders placed in November 2017 (12%) and in February and March 2018 (14% and 19%). |
| [Reviews](images/04-reviews.png) | The share of 1-2 star reviews is about 9-12% up to the estimated date, then 32% at 1-3 days late and 68-80% beyond. Orders from several sellers get 1-2 stars 47% of the time, against 13% for single items. |
| [Sellers](images/05-sellers.png) | Sellers missed the courier handover deadline on 9% of delivered orders. Those orders were late 20.8% of the time, against 5.4%, and started 28% of all late orders. The top 10% of 3,095 sellers made 67.5% of item sales. |
| [Distance](images/06-distance.png) | Under 100 km from the seller, delivery takes 6.4 days and 4.5% arrive late. Over 2,000 km it takes 21.1 days and 12.0% are late. Freight adds 29% to the item price in Roraima and 14% in São Paulo. |
| [Customers](images/07-customers.png) | Only 3.1% of customers ordered more than once. The rate is about 3% whether the first order got 1-2, 3 or 4-5 stars. |
| [Complaints](images/08-complaints.png) | In 1-2 star reviews with a comment, late orders mostly say the item hasn't arrived (58%). On-time orders most often say an item was wrong or missing (21%). |
| [What to fix](images/09-what-to-fix.png) | Three fixes in order of impact, with a what-if: if every missed handover had been met, about 1,346 late orders and 715 low reviews would have been avoided over the two years. |

These are patterns in the data, not proven causes. The what-if is a rough guide to the size of the prize, not a forecast.

## What I'd recommend

1. **Hold sellers to the handover deadline.** Track each seller's handover rate, warn sellers who slip and route their orders to faster couriers.
2. **Make split orders feel like one.** Tell customers at checkout that items arrive separately, with tracking for each parcel.
3. **Set the delivery estimate by distance.** A shorter, honest estimate could win sales at checkout. Keep a buffer for long routes to the North and North-East, and test the change first.

Loyalty is a separate problem: almost every customer bought once, whatever the service, so better delivery alone won't bring them back.

## What's in this repository

| Path | What it is |
| --- | --- |
| [Olist Store Analysis.pbix](Olist%20Store%20Analysis.pbix) | The report, with the data loaded. Open it in [Power BI Desktop](https://www.microsoft.com/power-platform/products/power-bi/desktop) (free, Windows). |
| [Olist Store Analysis.pdf](Olist%20Store%20Analysis.pdf) | All nine pages, for viewing without Power BI. |
| [images/](images) | One PNG per page. |
| [report/](report) | The same report as a Power BI project (PBIP): pages as JSON and the data model as TMDL text, so every measure and visual can be read and compared in Git. |
| [tools/](tools) | Python scripts that write the report: `build_model.py` writes the data model and DAX measures, `build_report.py` writes the theme, page backgrounds and all 84 visuals. |
| [analysis/](analysis) | A Python notebook ([olist_deep_dive.ipynb](analysis/olist_deep_dive.ipynb)) that recomputes every figure with pandas, including distances and complaint themes. |
| [checks/](checks) | SQL queries that rebuild the headline figures from the raw CSV files, with a script to run them. |
| [docs/findings-guide.md](docs/findings-guide.md) | How each figure is calculated, its limits, and questions to expect about it. |

## How it works

**Data model.** A star schema built in Power Query from the nine Olist CSV files. Orders is the centre. Order-level features are worked out in Power Query: days against the estimate, basket type, whether the seller met the handover deadline, the straight-line distance from customer to seller (haversine, from averaged postcode coordinates), and each customer's order number. A Date table drives the monthly charts. All figures are DAX measures in one Metrics table, grouped into display folders.

**Complaint themes.** Reviews are in Portuguese. Each 1-2 star review with a comment gets one theme from key words (for example *não recebi*, "I haven't received it"). The first matching theme wins. 27% of comments fit no theme.

**What-if.** A buttons slicer sets the share of missed handovers fixed. Fixed orders are assumed to be late at the rate of orders where the seller met the deadline (5.4%), and each late order avoided gets 1-2 stars at the on-time rate (9%) instead of the late rate (62%).

**Design.** Page backgrounds, the theme and every visual are generated by `tools/build_report.py`. Colour carries meaning: teal for on time or good, orange for late or bad, amber for the in-between.

## Definitions

- **Item sales:** the sum of item prices in Brazilian reais (R$), excluding freight, for every order status.
- **On time:** delivered on or before the estimated delivery date, comparing dates only. Delivery figures use delivered orders that have both dates.
- **Low score:** a review of 1 or 2 stars.
- **Customers:** unique customer IDs (`customer_unique_id`). A repeat customer placed two or more orders.
- **Handover deadline:** the `shipping_limit_date` Olist gives the seller. Missed means the parcel reached the courier after it.
- 2016 and 2018 are part years. Monthly charts run from January 2017 to August 2018.

## Running it yourself

1. Download the dataset from [Kaggle](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) and unzip it into one folder.
2. **Check the figures with SQL** (Python 3.10 or later, nothing to install):

   ```bash
   python checks/run_checks.py path/to/the/folder
   ```

3. **Rerun the notebook** (`pip install -r requirements.txt`):

   ```bash
   python analysis/build_notebook.py path/to/the/folder
   ```

4. **Open the Power BI project.** Open `report/Olist Store Analysis.pbip`, go to Transform data > Edit parameters, set **DataFolder** to your folder (ending in `\`), and refresh. To rebuild the report from code, close Power BI Desktop and run `python tools/build_model.py` and `python tools/build_report.py`.

## How this was made

I built the original Olist analysis and dashboards in 2024 on the Generation UK & Ireland Data Analytics Bootcamp. Those reports lived in the bootcamp's Power BI workspace, which I can no longer open. In December 2026 I had the report rebuilt and extended into this version.

The rebuild was AI-assisted. Claude, Anthropic's AI assistant, wrote the data model, measures, page generator, notebook and checks, and built the pages in Power BI Desktop to my brief. I set the direction, reviewed every page and approved the findings. Every figure in the report was matched between DAX in Power BI and pandas in the notebook, and the headline figures were also rebuilt in SQL.

The rebuild also corrected two claims from the 2024 version:

| 2024 version | Rebuild |
| --- | --- |
| An 85% delivery success rate | 93.23% of delivered orders with both dates arrived on time. The 85% figure couldn't be reproduced. |
| Late delivery caused most negative reviews | Late orders were far more likely to get a low score, but most low scores came from orders that arrived on time, and the data can't prove cause. |

## Data and licence

The data belongs to Olist and is published on Kaggle under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The `.pbix` file contains a copy of that data, so this repository is shared under the same licence, for non-commercial use with credit to Olist. The raw CSV files aren't included.

## Limits

- Distances are straight lines between the average coordinates of postcode prefixes, not road distances.
- Key-word themes are approximate, and only cover 1-2 star reviews that have a comment.
- The data can't show sales lost to long delivery estimates, or why customers didn't come back.
- Customer location is the state on the customer record.
