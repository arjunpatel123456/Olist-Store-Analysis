"""Build the Power BI report pages, theme and page backgrounds as code.

Power BI Desktop saves reports in the PBIR format: one JSON file per page and
per visual. This script writes those files from the layout below, so the
design stays consistent and every change is reviewable in Git.

Usage: python tools/build_report.py   (close Power BI Desktop first)
"""

import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

ROOT = Path(__file__).resolve().parents[1] / "report" / "Olist Store Analysis.Report"
DEFN = ROOT / "definition"
RES = ROOT / "StaticResources" / "RegisteredResources"
SCHEMA = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"

# Palette: one meaning per colour, used the same way on every page.
INK, MUTED, PAPER, CARD, LINE = "#172033", "#5B6577", "#F4F1EA", "#FFFFFF", "#E6E1D6"
BLUE, TEAL, CORAL, AMBER, GREY = "#2F5D8C", "#2A9D8F", "#E4572E", "#F3A712", "#8D99AE"
W, H = 1280, 720
M = "Metrics"  # the measures table

# --------------------------------------------------------------------------- JSON helpers


def lit(value):
    return {"expr": {"Literal": {"Value": value}}}


def text(value):
    return lit("'" + value.replace("'", "''") + "'")


def num(value):
    return lit(f"{value}D")


def colour(hex_code):
    return {"solid": {"color": text(hex_code)}}


def boolean(value):
    return lit("true" if value else "false")


def field(entity, prop, kind="Measure"):
    return {kind: {"Expression": {"SourceRef": {"Entity": entity}}, "Property": prop}}


def measure(prop, entity=M):
    return field(entity, prop, "Measure")


def column(entity, prop):
    return field(entity, prop, "Column")


def projection(f, display=None):
    kind = "Measure" if "Measure" in f else "Column"
    entity = f[kind]["Expression"]["SourceRef"]["Entity"]
    prop = f[kind]["Property"]
    p = {"field": f, "queryRef": f"{entity}.{prop}", "nativeQueryRef": prop}
    if kind == "Column":
        p["active"] = True
    if display:
        p["displayName"] = display
    return p


def query_ref(f):
    kind = "Measure" if "Measure" in f else "Column"
    return f'{f[kind]["Expression"]["SourceRef"]["Entity"]}.{f[kind]["Property"]}'


def colour_by(measure_name, selector_ref=None):
    """Fill driven by a measure that returns a hex colour."""
    sel = {"data": [{"dataViewWildcard": {"matchingOption": 1}}]}
    if selector_ref:
        sel["metadata"] = selector_ref
    return {"properties": {"fill": {"solid": {"color": {"expr": measure(measure_name)}}}}, "selector": sel}


def series_colour(col_field, value, hex_code):
    kind_col = col_field["Column"]
    return {
        "properties": {"fill": colour(hex_code)},
        "selector": {"data": [{"scopeId": {"Comparison": {
            "ComparisonKind": 0,
            "Left": {"Column": kind_col},
            "Right": {"Literal": {"Value": "'" + value + "'"}}}}}]},
    }


_counter = {"filter": 0}


def _name(prefix):
    _counter["filter"] += 1
    return f"{prefix}{_counter['filter']:04d}"


def filter_in(col_field, values, not_in=False):
    entity, prop = col_field["Column"]["Expression"]["SourceRef"]["Entity"], col_field["Column"]["Property"]
    cond = {"In": {"Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "x"}}, "Property": prop}}],
                   "Values": [[{"Literal": {"Value": v}}] for v in values]}}
    if not_in:
        cond = {"Not": {"Expression": cond}}
    return {"name": _name("f"), "field": col_field, "type": "Categorical",
            "filter": {"Version": 2, "From": [{"Name": "x", "Entity": entity, "Type": 0}],
                       "Where": [{"Condition": cond}]}}


def only(col_field, *values):
    return filter_in(col_field, ["'" + v + "'" for v in values])


def not_blank(col_field):
    return filter_in(col_field, ["null"], not_in=True)


def top_n(col_field, by_measure, n):
    entity, prop = col_field["Column"]["Expression"]["SourceRef"]["Entity"], col_field["Column"]["Property"]
    m_entity = by_measure["Measure"]["Expression"]["SourceRef"]["Entity"]
    return {"name": _name("t"), "field": col_field, "type": "TopN", "filter": {
        "Version": 2,
        "From": [{"Name": "subquery", "Expression": {"Subquery": {"Query": {
            "Version": 2,
            "From": [{"Name": "s", "Entity": entity, "Type": 0}, {"Name": "m", "Entity": m_entity, "Type": 0}],
            "Select": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": prop}, "Name": "field"}],
            "OrderBy": [{"Direction": 2, "Expression": {"Measure": {
                "Expression": {"SourceRef": {"Source": "m"}}, "Property": by_measure["Measure"]["Property"]}}}],
            "Top": n}}}, "Type": 2},
            {"Name": "s", "Entity": entity, "Type": 0}],
        "Where": [{"Condition": {"In": {
            "Expressions": [{"Column": {"Expression": {"SourceRef": {"Source": "s"}}, "Property": prop}}],
            "Table": {"SourceRef": {"Source": "subquery"}}}}}]}}


FULL_MONTHS = lambda: only(column("Date", "Full months"), "Yes")  # noqa: E731

# --------------------------------------------------------------------------- visuals


class Page:
    def __init__(self, key, name, chapter, headline, hidden=False):
        self.key, self.name, self.chapter, self.headline, self.hidden = key, name, chapter, headline, hidden
        self.visuals, self.panels = [], []
        self.z = 0

    def add(self, x, y, w, h, visual, filters=None, panel=True):
        self.z += 1000
        name = f"{self.key}{len(self.visuals):02d}"
        v = {"$schema": f"{SCHEMA}/visualContainer/2.15.0/schema.json", "name": name,
             "position": {"x": x, "y": y, "z": self.z, "height": h, "width": w, "tabOrder": self.z},
             "visual": visual}
        if filters:
            v["filterConfig"] = {"filters": filters}
        self.visuals.append(v)
        if panel:
            self.panels.append((x, y, w, h))
        return v


def container(title=None, subtitle=None, pad=12):
    objs = {"padding": [{"properties": {k: num(pad) for k in ("top", "bottom", "left", "right")}}]}
    if title:
        objs["title"] = [{"properties": {"show": boolean(True), "text": text(title), "fontColor": colour(INK),
                                         "fontSize": num(12), "fontFamily": text("Segoe UI Semibold"),
                                         "titleWrap": boolean(True)}}]
    else:
        objs["title"] = [{"properties": {"show": boolean(False)}}]
    if subtitle:
        objs["subTitle"] = [{"properties": {"show": boolean(True), "text": text(subtitle), "fontColor": colour(MUTED),
                                            "fontSize": num(9), "titleWrap": boolean(True)}}]
    objs["background"] = [{"properties": {"show": boolean(False)}}]
    objs["border"] = [{"properties": {"show": boolean(False)}}]
    objs["visualHeader"] = [{"properties": {"show": boolean(False)}}]
    objs["actionButtonSection"] = [{"properties": {"show": boolean(False)}}]
    return objs


def textbox(paragraphs, pad=0):
    """paragraphs: list of lists of (text, style dict)."""
    paras = []
    for runs in paragraphs:
        p = {"textRuns": [{"value": t, "textStyle": style} for t, style in runs]}
        paras.append(p)
    return {"visualType": "textbox",
            "objects": {"general": [{"properties": {"paragraphs": paras}}]},
            "visualContainerObjects": {"background": [{"properties": {"show": boolean(False)}}],
                                       "padding": [{"properties": {k: num(pad) for k in ("top", "bottom", "left", "right")}}],
                                       "visualHeader": [{"properties": {"show": boolean(False)}}]},
            "drillFilterOtherVisuals": True}


def style(size, colour_hex=INK, bold=False, font="Segoe UI"):
    s = {"fontFamily": font, "fontSize": f"{size}pt", "color": colour_hex}
    if bold:
        s["fontWeight"] = "bold"
    return s


def kpi(label, measure_name, accent=INK, size=26, subtitle=None):
    return {"visualType": "card",
            "query": {"queryState": {"Values": {"projections": [projection(measure(measure_name), label)]}}},
            "objects": {"labels": [{"properties": {"color": colour(accent), "fontSize": num(size),
                                                   "fontFamily": text("Segoe UI Semibold")}}],
                        "categoryLabels": [{"properties": {"show": boolean(False)}}]},
            "visualContainerObjects": container(label, subtitle),
            "drillFilterOtherVisuals": True}


def chart(kind, category, values, title, subtitle=None, series=None, values2=None, fill=None,
          labels=True, value_axis=False, sort=None, extra=None, legend=False, label_size=9, axis_start=None):
    state = {"Category": {"projections": [projection(category)]},
             "Y": {"projections": [projection(v) for v in values]}}
    if series:
        state["Series"] = {"projections": [projection(series)]}
    if values2:
        state["Y2"] = {"projections": [projection(v) for v in values2]}
    objects = {
        "labels": [{"properties": {"show": boolean(labels), "color": colour(INK), "fontSize": num(label_size)}}],
        "valueAxis": [{"properties": {"show": boolean(value_axis), "gridlineShow": boolean(value_axis),
                                      "gridlineColor": colour(LINE), "labelColor": colour(MUTED),
                                      "fontSize": num(9), "showAxisTitle": boolean(False)}}],
        "categoryAxis": [{"properties": {"labelColor": colour(MUTED), "fontSize": num(9),
                                         "showAxisTitle": boolean(False)}}],
        "legend": [{"properties": {"show": boolean(legend), "position": text("TopLeft"),
                                   "labelColor": colour(MUTED), "fontSize": num(9)}}],
    }
    if axis_start is not None:
        objects["valueAxis"][0]["properties"]["start"] = num(axis_start)
    if fill:
        objects["dataPoint"] = fill if isinstance(fill, list) else [{"properties": {"fill": colour(fill)}}]
    if extra:
        objects.update(extra)
    q = {"queryState": state}
    if sort:
        f, direction = sort
        q["sortDefinition"] = {"sort": [{"field": f, "direction": direction}], "isDefaultSort": False}
    return {"visualType": kind, "query": q, "objects": objects,
            "visualContainerObjects": container(title, subtitle), "drillFilterOtherVisuals": True}


# --------------------------------------------------------------------------- the pages

O, C, R, S, P, D = "Orders", "Customers", "Reviews", "Sellers", "Payments", "Date"
pages = []

H1 = lambda t: [(t, style(20, INK, True, "Segoe UI Semibold"))]  # noqa: E731
BODY = lambda t, c=INK: (t, style(10.5, c))  # noqa: E731
BOLD = lambda t, c=INK: (t, style(10.5, c, True))  # noqa: E731


def page(key, name, chapter, headline):
    p = Page(key, name, chapter, headline)
    pages.append(p)
    return p


# 1 ---------------------------------------------------------------- Overview
p = page("ov", "Overview", "01  OVERVIEW",
         "Olist grew fast, and its reviews hold up until an order runs late. Then they collapse.")
tiles = [("Item sales", "KPI item sales", INK), ("Orders", "KPI orders", INK), ("Customers", "KPI customers", INK),
         ("Delivered on time", "KPI on time", TEAL), ("Average review", "KPI average score", INK),
         ("Repeat customers", "KPI came back", CORAL)]
for i, (label, m_name, accent) in enumerate(tiles):
    p.add(24 + i * 208, 132, 192, 92, kpi(label, m_name, accent, 22))
p.add(24, 240, 600, 448, chart(
    "areaChart", column(D, "Month"), [measure("Item sales")], "Item sales by month (R$)",
    "Black Friday, November 2017, was the peak. 2018 held at about R$0.9m a month.",
    fill=BLUE, labels=False, value_axis=True), [FULL_MONTHS()])
p.add(640, 240, 616, 448, textbox([
    [("What the data shows", style(13, INK, True, "Segoe UI Semibold"))],
    [("", style(6))],
    [BOLD("1  The promise is padded. "), BODY("Customers are told about 24 days. Orders take about 12.")],
    [("", style(5))],
    [BOLD("2  Late is what hurts. "), BODY("9% of reviews for on-time orders give 1 or 2 stars. For late orders it's 62%.")],
    [("", style(5))],
    [BOLD("3  Sellers cause much of it. "), BODY("When a seller misses the courier handover, the order is late 21% of the time, against 5%.")],
    [("", style(5))],
    [BOLD("4  Split orders disappoint. "), BODY("Orders from several sellers get 1 or 2 stars 47% of the time.")],
    [("", style(5))],
    [BOLD("5  Distance costs twice. "), BODY("Over 2,000 km, delivery takes 21 days and 12% arrive late. Freight adds up to 29% to the price.")],
    [("", style(5))],
    [BOLD("6  Almost nobody comes back. "), BODY("3% of customers ordered again, whatever their first review said.")],
    [("", style(8))],
    [("Use the tabs at the top to follow an order from checkout to review.", style(9, MUTED))],
], pad=16))

# 2 ---------------------------------------------------------------- Growth
p = page("gr", "Growth", "02  GROWTH AND DEMAND",
         "Black Friday 2017 brought nearly five times a normal day's orders")
p.add(24, 132, 1232, 260, chart(
    "lineChart", column(D, "Date"), [measure("Orders count")], "Orders per day",
    "24 November 2017: 1,176 orders, 4.7 times the November average.",
    fill=BLUE, labels=False, value_axis=True,
    extra={"lineStyles": [{"properties": {"strokeWidth": lit("2L")}}]}), [FULL_MONTHS()])
heat = {
    "visualType": "pivotTable",
    "query": {"queryState": {
        "Rows": {"projections": [projection(column(O, "Weekday"))]},
        "Columns": {"projections": [projection(column(O, "Hour"))]},
        "Values": {"projections": [projection(measure("Orders count"))]}}},
    "objects": {
        "values": [
            {"properties": {"backColor": {"solid": {"color": {"expr": measure("Colour heat")}}},
                            "fontColor": {"solid": {"color": {"expr": measure("Colour heat")}}}},
             "selector": {"data": [{"dataViewWildcard": {"matchingOption": 1}}], "metadata": f"{M}.Orders count"}},
            {"properties": {"fontSize": num(7)}}],
        "columnHeaders": [{"properties": {"fontColor": colour(MUTED), "fontSize": num(8),
                                          "backColor": colour(CARD), "outline": text("None")}}],
        "rowHeaders": [{"properties": {"fontColor": colour(MUTED), "fontSize": num(9),
                                       "backColor": colour(CARD), "outline": text("None")}}],
        "grid": [{"properties": {"gridVertical": boolean(True), "gridVerticalColor": colour(CARD),
                                 "gridHorizontal": boolean(True), "gridHorizontalColor": colour(CARD),
                                 "rowPadding": num(1), "outlineColor": colour(CARD)}}],
        "subTotals": [{"properties": {"rowSubtotals": boolean(False), "columnSubtotals": boolean(False)}}],
    },
    "visualContainerObjects": container("When people order: orders by weekday and hour",
                                        "Darker = more orders. Most orders come between 10:00 and 22:00. On Sundays they start later and peak in the evening."),
    "drillFilterOtherVisuals": True}
p.add(24, 408, 800, 280, heat)
p.add(840, 408, 416, 280, chart(
    "clusteredColumnChart", column(P, "Instalment band"), [measure("Average payment")],
    "Average card payment by number of instalments (R$)",
    "67% of card payments were split. Bigger purchases were split into more instalments.",
    fill=BLUE, sort=(column(P, "Instalment band"), "Ascending")), [only(column(P, "payment_type"), "credit_card")])

# 3 ---------------------------------------------------------------- Promise
p = page("pr", "Promise", "03  THE DELIVERY PROMISE", "Olist promises about 24 days and delivers in about 12")
for i, (label, m_name, accent, sub) in enumerate([
        ("Promised, on average", "KPI promised days", GREY, "From purchase to the estimated date"),
        ("Delivered, on average", "KPI actual days", BLUE, "From purchase to delivery"),
        ("Typical days early", "KPI days early", TEAL, "Median, delivered orders")]):
    p.add(24, 132 + i * 192, 220, 172, kpi(label, m_name, accent, 30, sub))
p.add(260, 132, 996, 270, chart(
    "lineChart", column(D, "Month"), [measure("Average promised days"), measure("Average actual days")],
    "Promised and actual days to delivery, by month of purchase",
    "Grey: promised. Blue: actual. The gap was widest in early 2017; by August 2018 the promise was down to 16 days.",
    fill=[{"properties": {"fill": colour(GREY)}, "selector": {"metadata": f"{M}.Average promised days"}},
          {"properties": {"fill": colour(BLUE)}, "selector": {"metadata": f"{M}.Average actual days"}}],
    labels=False, value_axis=True,
    extra={"lineStyles": [{"properties": {"strokeWidth": lit("3L")}}]}), [FULL_MONTHS()])
p.add(260, 418, 996, 270, chart(
    "clusteredColumnChart", column(D, "Month"), [measure("Late %")], "Late deliveries by month of purchase",
    "Two breakdowns: Black Friday 2017 (12%), then February and March 2018 (14% and 19%).",
    fill=[colour_by("Colour late month")], label_size=8), [FULL_MONTHS()])

# 4 ---------------------------------------------------------------- Reviews
p = page("rv", "Reviews", "04  THE REVIEW CLIFF", "Late orders get 1 or 2 stars 62% of the time, against 9% when on time")
p.add(24, 132, 800, 556, chart(
    "lineClusteredColumnComboChart", column(O, "Days band"), [measure("Low score %")],
    "1 or 2 star reviews by delivery date against the estimate",
    "Columns: share of 1-2 star reviews. Line: average score out of 5. Just 1-3 days late triples the share.",
    values2=[measure("Average score")], fill=[colour_by("Colour days band"),
                                              {"properties": {"fill": colour(INK)}, "selector": {"metadata": f"{M}.Average score"}}],
    sort=(column(O, "Days band"), "Ascending"),
    extra={"lineStyles": [{"properties": {"strokeWidth": lit("3L")}}]}), [not_blank(column(O, "Days band"))])
p.add(840, 132, 416, 270, chart(
    "clusteredBarChart", column(O, "Basket"), [measure("Low score %")], "1 or 2 star reviews by type of order",
    "Several sellers means several parcels, arriving on different days.",
    fill=[colour_by("Colour basket")], sort=(column(O, "Basket"), "Ascending")), [not_blank(column(O, "Basket"))])
p.add(840, 418, 200, 270, kpi("Average review, on time", "KPI score on time", TEAL, 26, "Delivered by the estimate"))
p.add(1056, 418, 200, 270, kpi("Average review, late", "KPI score late", CORAL, 26, "Delivered after the estimate"))

# 5 ---------------------------------------------------------------- Sellers
p = page("se", "Sellers", "05  SELLER OR COURIER?",
         "When sellers miss the courier handover, orders are four times as likely to be late")
p.add(24, 132, 380, 330, chart(
    "clusteredColumnChart", column(O, "Handover"), [measure("Late %")], "Late deliveries by seller handover",
    "Olist gives each seller a deadline to hand the parcel to the courier.",
    fill=[colour_by("Colour handover")]), [not_blank(column(O, "Handover"))])
p.add(24, 478, 380, 210, kpi("Late orders that began with a missed handover", "KPI missed handover share", CORAL, 34,
                             "Sellers missed the deadline on 9% of delivered orders"))
p.add(420, 132, 404, 556, chart(
    "lineChart", column(S, "Sales percentile"), [measure("Cumulative sales share")],
    "Cumulative share of item sales, sellers ranked largest first",
    "The top 10% of 3,095 sellers made 67% of item sales. Axis: seller percentile.",
    fill=BLUE, labels=False, value_axis=True, axis_start=0, extra={"lineStyles": [{"properties": {"strokeWidth": lit("3L")}}]}))
scatter = {
    "visualType": "scatterChart",
    "query": {"queryState": {
        "Category": {"projections": [projection(column(S, "seller_id"))]},
        "X": {"projections": [projection(measure("Seller orders"))]},
        "Y": {"projections": [projection(measure("Seller low score %"))]}}},
    "objects": {"dataPoint": [{"properties": {"fill": colour(BLUE), "transparency": num(40)}}],
                "valueAxis": [{"properties": {"labelColor": colour(MUTED), "showAxisTitle": boolean(True),
                                              "gridlineColor": colour(LINE)}}],
                "categoryAxis": [{"properties": {"labelColor": colour(MUTED), "showAxisTitle": boolean(True),
                                                 "gridlineShow": boolean(False)}}]},
    "visualContainerObjects": container("Sellers with 50+ orders: size against 1-2 star share",
                                        "429 sellers. The big sellers near the top are where fixes pay off most."),
    "drillFilterOtherVisuals": True}
p.add(840, 132, 416, 556, scatter)

# 6 ---------------------------------------------------------------- Distance
p = page("di", "Distance", "06  THE COST OF DISTANCE",
         "Customers 2,000 km from their seller wait three times as long, and pay more for freight")
p.add(24, 132, 600, 556, chart(
    "lineClusteredColumnComboChart", column(O, "Distance band"), [measure("Average actual days")],
    "Days to deliver and late share, by distance from the seller",
    "Straight-line distance between customer and seller postcodes. Columns: average days. Line: share late.",
    values2=[measure("Late %")], fill=[{"properties": {"fill": colour(BLUE)}, "selector": {"metadata": f"{M}.Average actual days"}},
                                       {"properties": {"fill": colour(CORAL)}, "selector": {"metadata": f"{M}.Late %"}}],
    sort=(column(O, "Distance band"), "Ascending"),
    extra={"lineStyles": [{"properties": {"strokeWidth": lit("3L")}}]}), [not_blank(column(O, "Distance band"))])
p.add(640, 132, 616, 420, chart(
    "clusteredColumnChart", column(C, "customer_state"), [measure("Freight share")],
    "Freight as a share of item price, by customer state",
    "Orange: over 20%. Northern and north-eastern states pay the most; Sao Paulo the least (14%).",
    fill=[colour_by("Colour freight")], labels=False, value_axis=True,
    sort=(measure("Freight share"), "Descending")))
p.add(640, 568, 300, 120, kpi("Seller in the same state", "KPI days same state", TEAL, 24, "Average days to deliver"))
p.add(956, 568, 300, 120, kpi("Seller in another state", "KPI days other state", CORAL, 24, "Average days to deliver"))

# 7 ---------------------------------------------------------------- Customers
p = page("cu", "Customers", "07  CUSTOMERS",
         "97% of customers ordered once, and a bad first review made no difference")
p.add(24, 132, 300, 260, kpi("Repeat customers", "KPI came back", CORAL, 40, "Placed two or more orders"))
p.add(24, 408, 300, 280, kpi("Customers", "KPI customers", INK, 40, "Unique customer IDs, Sept 2016 to Aug 2018"))
p.add(340, 132, 916, 260, chart(
    "clusteredColumnChart", column(O, "Review group"), [measure("Came back %")],
    "Customers who ordered again, by the review on their first order",
    "About 3% in every group. People mostly buy one thing from a marketplace, whatever the service.",
    fill=[colour_by("Colour review group")], sort=(column(O, "Review group"), "Ascending")),
    [not_blank(column(O, "Review group"))])
p.add(340, 408, 916, 280, chart(
    "clusteredColumnChart", column(C, "customer_state"), [measure("Share of customers")],
    "Where customers live: share of customers, top 10 states",
    "Sao Paulo state alone has 42% of customers.", fill=BLUE,
    sort=(measure("Share of customers"), "Descending")),
    [top_n(column(C, "customer_state"), measure("Customers (unique)"), 10)])

# 8 ---------------------------------------------------------------- Complaints
p = page("co", "Complaints", "08  WHAT LOW REVIEWS SAY",
         "Late orders bring ‘where is it?’ On-time orders bring ‘wrong or missing item’")
delivery = column(O, "Delivery")
p.add(24, 132, 800, 556, chart(
    "clusteredBarChart", column(R, "Complaint theme"), [measure("Theme share")],
    "Themes in 1-2 star reviews with a comment, as a share of each group",
    "10,889 reviews. Teal: order arrived on time. Orange: order arrived late.",
    series=delivery, fill=[series_colour(delivery, "On time", TEAL), series_colour(delivery, "Late", CORAL)],
    sort=(column(R, "Complaint theme"), "Ascending")),
    [not_blank(column(R, "Complaint theme")), only(delivery, "On time", "Late")])
p.add(840, 132, 416, 556, textbox([
    [("How the themes were found", style(13, INK, True, "Segoe UI Semibold"))],
    [("", style(6))],
    [BODY("Reviews are written in Portuguese. Each 1 or 2 star review with a comment gets one theme, from key words "
          "in the text. The first theme that matches wins, so ‘still not received, past the deadline’ counts as "
          "Not received.")],
    [("", style(6))],
    [BOLD("Examples of the key words")],
    [BODY("não recebi – I haven't received it")],
    [BODY("atraso, prazo – delay, deadline")],
    [BODY("produto errado, faltando – wrong product, missing")],
    [BODY("com defeito, quebrado – faulty, broken")],
    [BODY("qualidade – quality")],
    [BODY("devolução, reembolso – return, refund")],
    [("", style(6))],
    [BOLD("Why it matters")],
    [BODY("For on-time orders, the top complaint is a wrong or missing item. Many of these are orders split across "
          "sellers, where one parcel has arrived and another hasn't.")],
    [("", style(6))],
    [("Key-word matching is approximate: 27% of comments fit no theme.", style(9, MUTED))],
], pad=16))

# 9 ---------------------------------------------------------------- Action
p = page("ac", "What to fix", "09  WHAT TO FIX FIRST", "Three fixes, in order of impact")
p.add(24, 132, 600, 556, textbox([
    [("1  Hold sellers to the handover deadline", style(13, INK, True, "Segoe UI Semibold"))],
    [BODY("A missed handover starts 28% of late orders. Track each seller's handover rate, warn sellers who slip, "
          "and route their orders to faster couriers. Use the buttons on the right to size the prize.")],
    [("", style(8))],
    [("2  Make split orders feel like one", style(13, INK, True, "Segoe UI Semibold"))],
    [BODY("Orders from several sellers get 1 or 2 stars 47% of the time, and the complaints are about missing items. "
          "Show customers at checkout that items arrive separately, with a tracking link for each parcel.")],
    [("", style(8))],
    [("3  Set the delivery estimate by distance", style(13, INK, True, "Segoe UI Semibold"))],
    [BODY("The typical order arrives 12 days early. A shorter, honest estimate could win sales at checkout; keep a "
          "buffer for long routes to the North and North-East, where orders are late most often. "
          "This data can't show sales lost to long estimates, so test it first.")],
    [("", style(8))],
    [("Customer loyalty is a separate problem: 97% of customers bought once whatever their experience, "
      "so better service alone won't bring them back.", style(9.5, MUTED))],
], pad=16))
slicer = {
    "visualType": "slicer",
    "query": {"queryState": {"Values": {"projections": [projection(column("Handover fix", "Share fixed"))]}}},
    "objects": {"data": [{"properties": {"mode": text("Basic")}}],
                "general": [{"properties": {"orientation": lit("1D")}}],
                "selection": [{"properties": {"singleSelect": boolean(True), "selectAllCheckboxEnabled": boolean(False)}}],
                "header": [{"properties": {"show": boolean(False)}}],
                "items": [{"properties": {"fontColor": colour(INK), "textSize": num(11)}}]},
    "visualContainerObjects": container("What if sellers met the handover deadline?",
                                        "Pick the share of missed handovers fixed. With none picked, all are fixed."),
    "drillFilterOtherVisuals": True}
p.add(640, 132, 616, 120, slicer)
p.add(640, 268, 300, 200, kpi("Late orders avoided", "KPI late avoided", TEAL, 40, "Over the two years"))
p.add(956, 268, 300, 200, kpi("1-2 star reviews avoided", "KPI low avoided", TEAL, 40, "Over the two years"))
p.add(640, 484, 616, 204, textbox([
    [("How the estimate works", style(11, INK, True, "Segoe UI Semibold"))],
    [BODY("Orders with a missed handover were late 20.8% of the time, against 5.4% when the seller met it. "
          "The estimate assumes fixed orders would be late at the lower rate, and that each late order avoided "
          "would get 1-2 stars as often as on-time orders (9%) instead of late ones (62%).")],
    [("", style(4))],
    [("A rough guide to the size of the prize, not a forecast.", style(9, MUTED))],
], pad=16))

# --------------------------------------------------------------------------- chrome shared by every page

NAV = {
    "visualType": "pageNavigator",
    "objects": {
        "text": [{"properties": {"fontColor": colour("#C9CFDA"), "fontSize": num(9), "fontFamily": text("Segoe UI")},
                  "selector": {"id": "default"}},
                 {"properties": {"fontColor": colour(INK)}, "selector": {"id": "selected"}},
                 {"properties": {"fontColor": colour("#FFFFFF")}, "selector": {"id": "hover"}}],
        "fill": [{"properties": {"show": boolean(True), "fillColor": colour(INK), "transparency": num(0)},
                  "selector": {"id": "default"}},
                 {"properties": {"fillColor": colour(AMBER)}, "selector": {"id": "selected"}},
                 {"properties": {"fillColor": colour("#26324A")}, "selector": {"id": "hover"}}],
        "outline": [{"properties": {"show": boolean(False)}}],
    },
    "visualContainerObjects": {"background": [{"properties": {"show": boolean(False)}}],
                               "padding": [{"properties": {k: num(0) for k in ("top", "bottom", "left", "right")}}],
                               "visualHeader": [{"properties": {"show": boolean(False)}}]},
    "drillFilterOtherVisuals": True}

FOOTER = ("Source: Olist public e-commerce dataset (Kaggle, CC BY-NC-SA 4.0), September 2016 to August 2018. "
          "Delivery figures use delivered orders with both dates. Analysis: Arjun Patel.")


def chrome(p):
    p.add(24, 11, 264, 22, textbox([[("OLIST", style(11, "#FFFFFF", True, "Segoe UI Semibold")),
                                     ("   From checkout to review", style(10, "#C9CFDA"))]]), panel=False)
    p.add(300, 6, 956, 32, json.loads(json.dumps(NAV)), panel=False)
    p.add(24, 54, 900, 20, textbox([[(p.chapter, style(9, "#B7791F", True, "Segoe UI Semibold"))]]), panel=False)
    p.add(24, 74, 1232, 48, textbox([H1(p.headline)]), panel=False)
    p.add(24, 696, 1232, 18, textbox([[(FOOTER, style(7.5, MUTED))]]), panel=False)


# --------------------------------------------------------------------------- backgrounds

def background(p, path, scale=2):
    img = Image.new("RGB", (W * scale, H * scale), PAPER)
    shadow = Image.new("RGBA", img.size, (0, 0, 0, 0))
    sd = ImageDraw.Draw(shadow)
    for x, y, w, h in p.panels:
        sd.rounded_rectangle([x * scale, (y + 2) * scale, (x + w) * scale, (y + h + 2) * scale],
                             radius=10 * scale, fill=(23, 32, 51, 34))
    shadow = shadow.filter(ImageFilter.GaussianBlur(6 * scale))
    img.paste(shadow, (0, 0), shadow)
    d = ImageDraw.Draw(img)
    for x, y, w, h in p.panels:
        d.rounded_rectangle([x * scale, y * scale, (x + w) * scale, (y + h) * scale],
                            radius=10 * scale, fill=CARD, outline=LINE, width=scale)
    d.rectangle([0, 0, W * scale, 44 * scale], fill=INK)                       # navigation bar
    d.rectangle([0, 44 * scale, W * scale, 47 * scale], fill=AMBER)           # accent rule
    d.rectangle([24 * scale, 690 * scale, (W - 24) * scale, 690 * scale + 1], fill=LINE)  # footer rule
    img.save(path, optimize=True)


# --------------------------------------------------------------------------- theme

THEME = {
    "name": "Olist deep dive",
    "dataColors": [BLUE, TEAL, CORAL, AMBER, GREY, "#6C8EBF", "#9BC1BC", "#C97B63"],
    "foreground": INK, "foregroundNeutralSecondary": MUTED, "foregroundNeutralTertiary": GREY,
    "background": CARD, "backgroundLight": PAPER, "backgroundNeutral": LINE, "tableAccent": BLUE,
    "good": TEAL, "neutral": GREY, "bad": CORAL, "maximum": BLUE, "center": "#8EAACB", "minimum": "#EEF2F7",
    "textClasses": {
        "callout": {"fontFace": "Segoe UI Semibold", "fontSize": 26, "color": INK},
        "title": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK},
        "header": {"fontFace": "Segoe UI Semibold", "fontSize": 12, "color": INK},
        "label": {"fontFace": "Segoe UI", "fontSize": 9, "color": MUTED},
    },
    "visualStyles": {
        "*": {"*": {
            "background": [{"show": False}], "border": [{"show": False}], "dropShadow": [{"show": False}],
            "visualHeader": [{"show": False}],
            "title": [{"fontColor": {"solid": {"color": INK}}, "fontSize": 12, "fontFamily": "Segoe UI Semibold"}],
            "valueAxis": [{"gridlineColor": {"solid": {"color": LINE}}, "gridlineStyle": "dotted"}],
        }},
        "page": {"*": {"outspace": [{"color": {"solid": {"color": PAPER}}}],
                       "background": [{"color": {"solid": {"color": PAPER}}, "transparency": 0}]}},
    },
}

# --------------------------------------------------------------------------- write everything


def write_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2, ensure_ascii=False), encoding="utf-8")


def main():
    pages_dir = DEFN / "pages"
    shutil.rmtree(pages_dir, ignore_errors=True)
    for old in RES.glob("*"):
        old.unlink()

    theme_name = "olist-deep-dive-theme.json"
    write_json(RES / theme_name, THEME)
    images = []
    for p in pages:
        chrome(p)
        bg = f"bg-{p.key}.png"
        background(p, RES / bg)
        images.append(bg)
        page_json = {
            "$schema": f"{SCHEMA}/page/2.1.0/schema.json", "name": p.key, "displayName": p.name,
            "displayOption": "FitToPage", "height": H, "width": W,
            "objects": {
                "background": [{"properties": {
                    "image": {"image": {
                        "name": text(bg),
                        "url": {"expr": {"ResourcePackageItem": {"PackageName": "RegisteredResources",
                                                                 "PackageType": 1, "ItemName": bg}}},
                        "scaling": text("Fit")}},
                    "transparency": num(0)}}],
                "outspace": [{"properties": {"color": colour(PAPER)}}],
            },
        }
        write_json(pages_dir / p.key / "page.json", page_json)
        for v in p.visuals:
            write_json(pages_dir / p.key / "visuals" / v["name"] / "visual.json", v)
    write_json(pages_dir / "pages.json", {
        "$schema": f"{SCHEMA}/pagesMetadata/1.1.0/schema.json",
        "pageOrder": [p.key for p in pages], "activePageName": pages[0].key})

    report = json.loads((DEFN / "report.json").read_text(encoding="utf-8"))
    report["themeCollection"]["customTheme"] = {
        "name": theme_name, "reportVersionAtImport": report["themeCollection"]["baseTheme"]["reportVersionAtImport"],
        "type": "RegisteredResources"}
    report["resourcePackages"] = [pkg for pkg in report["resourcePackages"] if pkg["name"] != "RegisteredResources"]
    report["resourcePackages"].append({
        "name": "RegisteredResources", "type": "RegisteredResources",
        "items": [{"name": theme_name, "path": theme_name, "type": "CustomTheme"}]
                 + [{"name": i, "path": i, "type": "Image"} for i in images]})
    write_json(DEFN / "report.json", report)
    print(f"Wrote {len(pages)} pages, {sum(len(p.visuals) for p in pages)} visuals")


if __name__ == "__main__":
    main()
