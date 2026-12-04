# Findings guide

How each figure in the report is calculated, what it can't tell you, and questions to expect about it. Figures are from the Olist public dataset, September 2016 to August 2018.

## The story in 30 seconds

Olist over-promises on time: it quotes about 24 days and delivers in about 12. That keeps reviews high, until an order is late. Then the share of 1-2 star reviews jumps from about 10% to 32% at one to three days late, and to 68-80% beyond a week. About a quarter of late orders start with a seller missing the courier handover deadline. Split orders and long distances make things worse. Customers rarely come back, whatever the experience.

## Page by page

### 1 Overview

| Figure | How it's calculated |
| --- | --- |
| R$13.6m item sales | Sum of item prices, excluding freight, for every order status. |
| 99,441 orders, 96,096 customers | Rows in the orders file; distinct `customer_unique_id`. |
| 93.2% on time | Delivered on or before the estimated date, dates only, out of delivered orders with both dates. |
| 4.09 average review | Mean of all review scores. |
| 3.1% repeat customers | Customers with two or more orders. |

**Expect:** *Why item sales and not payments?* Payments include freight, so they total more (about R$16.0m). Item sales measure what was sold.

### 2 Growth

- **Black Friday:** 24 November 2017 had 1,176 orders. The November 2017 daily average was about 250, so the peak was 4.7 times that.
- **Heatmap:** orders by weekday and hour of purchase. Most orders come between 10:00 and 22:00. Saturday has the fewest orders overall; Sundays start later and peak in the evening.
- **Instalments:** 67% of credit card payments were split. Average payment rises with the number of instalments.

**Expect:** *Why does this matter?* Peak days stress the delivery network, and the Promise page shows late deliveries rising for November 2017 orders.

### 3 Promise

- **24.4 days promised, 12.5 days delivered**, averages over delivered orders with both dates, counted from the purchase date.
- **12 days early** is the median of (delivery date minus estimated date), so half of orders arrived 12 or more days early.
- **Late share by month of purchase:** 12% for November 2017, 14% and 19% for February and March 2018. By August 2018 the average promise had fallen to 16 days.

**Expect:** *Is a long promise bad?* It protects reviews, but may lose sales at checkout. The data can't show lost sales, which is why the recommendation is to test a shorter estimate.

### 4 Reviews

- **The review cliff:** reviews grouped by days between delivery and the estimate. 1-2 star share: 9.1% (15+ days early), 8.9%, 10.3%, 12.4% (on the day), 32.2% (1-3 days late), 67.7%, 80.0%, 78.3% (15+ days late).
- **On time against late:** 9.28% of reviews give 1-2 stars for on-time orders, 62.41% for late. Average score 4.29 against 2.27.
- **Type of order:** 1-2 star share is 12.7% for single items, 24.7% for several items from one seller, 47.4% for several sellers.

**Expect:** *Does lateness cause bad reviews?* The data shows a strong link, and a sharp jump right at the estimated date, which is suggestive. It can't prove cause. Most low scores still come from on-time orders, because on-time orders are the large majority.

### 5 Sellers

- **Handover:** Olist gives each seller a `shipping_limit_date`. If the parcel reached the courier after it, the seller missed the deadline. That happened on 9% of delivered orders.
- **Late share:** 20.8% when the seller missed the deadline, 5.4% when it was met, so about four times as likely.
- **28% of late orders** (where the handover is known) began with a missed handover. In the other 72% the seller met the deadline, so the delay came after the handover.
- **Concentration:** sellers ranked by item sales; the top 10% of 3,095 sellers made 67.5% of item sales.
- **Scatter:** the 429 sellers with 50 or more orders, by order count and 1-2 star share.

**Expect:** *So is it the seller or the courier?* Both. Missed handovers explain about a quarter of late orders; the rest is in the courier's hands.

### 6 Distance

- **Distance:** straight-line (haversine) distance between the customer's and seller's postcode prefixes, using the average coordinates of each prefix. For orders with several sellers, the farthest seller counts.
- **Under 100 km:** 6.4 days, 4.5% late. **2,000 km and over:** 21.1 days, 12.0% late.
- **Same state:** 7.9 days. **Another state:** 15.1 days.
- **Freight share:** freight divided by item price, by customer state. About 29% in Roraima, 14% in São Paulo.

**Expect:** *Why straight-line distance?* Road distance isn't in the data. It's a fair proxy for comparing bands.

### 7 Customers

- **3.1%** of customers placed two or more orders.
- **Came back by first review:** each customer's first order (by purchase time) is grouped by its lowest review. The share who ordered again is about 3% in every group: 3.2% after 1-2 stars, 3.1% after 3 or 4-5 stars.
- São Paulo state has 42% of customers.

**Expect:** *Why doesn't a bad review matter?* People mostly buy one thing from a marketplace. Loyalty needs a different fix, such as marketing or a reason to return.

### 8 Complaints

- **Method:** each 1-2 star review with a comment gets one theme from Portuguese key words. Themes are checked in order (Not received, Late, Wrong or missing item, Damaged or faulty, Poor quality, Refunds and contact), and the first match wins. 10,889 reviews; 27% fit no theme ("Other").
- **Late orders:** 58% say the item hasn't arrived.
- **On-time orders:** the top theme is wrong or missing item (21%).

**Expect:** *How accurate is key-word matching?* Approximate. It's good enough to rank themes, not to count them exactly.

### 9 What to fix

- **What-if:** missed handover orders × (20.8% − 5.4%) = about 1,346 late orders avoided if every missed handover had been met. Each avoided late order is assumed to get 1-2 stars at the on-time rate (9%) instead of the late rate (62%), so about 715 low reviews avoided.
- The buttons scale this by the share of missed handovers fixed (0-100%).

**Expect:** *Is that a forecast?* No. It assumes fixed orders behave like orders where the seller met the deadline. It sizes the opportunity.

## Questions about the build

- **How did you check the numbers?** Every report figure was matched between DAX in Power BI and pandas in the notebook. The headline figures were also rebuilt in SQL (`checks/`).
- **What's PBIP?** Power BI's project format: the report and model are saved as text files, so changes can be reviewed in Git.
- **Was AI used?** Yes. The [project notes](../PROJECT_NOTES.md) describe the scope of the assistance and review.
