# Project notes

## Original analysis and report rebuild

I built the original Olist analysis and dashboards in 2024 on the Generation UK & Ireland Data Analytics Bootcamp. Those reports lived in the bootcamp's Power BI workspace, which I can no longer open. In December 2026 I had the report rebuilt and extended into this version.

For the AI-assisted rebuild, an AI assistant wrote the data model, measures, page generator, notebook and checks, and built the pages in Power BI Desktop to my brief. I set the direction, reviewed every page and approved the findings. Every figure in the report was matched between DAX in Power BI and pandas in the notebook, and the headline figures were also rebuilt in SQL.

The rebuild also corrected two claims from the 2024 version:

| 2024 version | Rebuild |
| --- | --- |
| An 85% delivery success rate | 93.23% of delivered orders with both dates arrived on time. The 85% figure couldn't be reproduced. |
| Late delivery caused most negative reviews | Late orders were far more likely to get a low score, but most low scores came from orders that arrived on time, and the data can't prove cause. |

See the [findings guide](docs/findings-guide.md) for metric definitions and checks.
