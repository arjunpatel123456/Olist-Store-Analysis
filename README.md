# Olist Store Analysis

I built the first analysis and dashboards for the [Olist dataset](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) during my data analytics bootcamp in 2024. For this nine-page Power BI rebuild, I set the brief and reviewed each page and the findings. The report follows 99,441 orders from September 2016 to August 2018 and shows how customer ratings varied with delivery delays.

[View the report PDF](Olist%20Store%20Analysis.pdf) · [Open the Power BI file](Olist%20Store%20Analysis.pbix) · [Read the findings guide](docs/findings-guide.md)

![Overview page](images/01-overview.png)

## What I found

Olist tells customers to expect delivery in about 24 days, and the typical order turns up in about 12. Most orders arrive early, so reviews are good: 4.09 out of 5 on average.

That changes the moment an order is late. On time, 9% of reviews give 1 or 2 stars. Late, it's 62%. Even one to three days late triples the share of bad reviews.

A lot of the lateness starts with the seller. Olist gives each seller a deadline to hand the parcel to the courier. When they miss it, the order is late 21% of the time, against 5% when they don't, and those orders account for 28% of all late deliveries.

Two other things make it worse:

- Orders split across several sellers get 1 or 2 stars 47% of the time, against 13% for a single item. Several sellers usually means several parcels, arriving on different days. For orders that arrive on time, the most common complaint is a wrong or missing item.
- Distance. Customers within 100 km of the seller wait about 6 days. Over 2,000 km it's 21 days, 12% arrive late, and freight adds up to 29% to the price.

Hardly anyone comes back: 3% of customers ordered a second time, and that was true whether their first review was good or bad.

These are patterns in the data, not proof of cause.

## What I'd do about it

1. Hold sellers to the handover deadline: track each seller's rate and test whether reminders or faster collections help. If every missed handover had been met, I estimate about 1,346 fewer late orders and 715 fewer bad reviews over the two years. That's a rough sizing, not a forecast.
2. Tell customers at checkout when items will arrive separately, and give each parcel its own tracking.
3. Try shorter delivery estimates on local routes, keep a wider margin on long ones, and check how often the new estimates are met before rolling them out.

Repeat custom is a separate problem. Better delivery alone won't fix it.

## Page by page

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
| [What to fix](images/09-what-to-fix.png) | The what-if estimates about 1,346 fewer late orders and 715 fewer low reviews if all missed handovers had met the deadline, using the observed rates in this dataset. |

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
| [Findings guide](docs/findings-guide.md) | How each figure is worked out, and its limits. |
| [Project notes](PROJECT_NOTES.md) | The 2024 original, the rebuild and what it corrected. |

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

## Data and licence

The data belongs to Olist and is published on Kaggle under [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). The `.pbix` file contains a copy of that data, so this repository is shared under the same licence, for non-commercial use with credit to Olist. The raw CSV files aren't included.

## Limits

- Distances are straight lines between the average coordinates of postcode prefixes, not road distances.
- Key-word themes are approximate, and only cover 1-2 star reviews that have a comment.
- The data can't show sales lost to long delivery estimates, or why customers didn't come back.
- Customer location is the state on the customer record.
