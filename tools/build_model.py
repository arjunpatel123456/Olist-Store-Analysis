"""Write the Power BI semantic model (TMDL files) for the report.

Usage: python tools/build_model.py   (with Power BI Desktop closed)

Indentation is written as 4 spaces here and converted to tabs, which TMDL expects.
The data folder is the DataFolder parameter; change it in Power BI under
Transform data > Edit parameters, or in expressions.tmdl.
"""
import re
from pathlib import Path

DEF = Path(__file__).resolve().parents[1] / "report" / "Olist Store Analysis.SemanticModel" / "definition"
CSV = '[Delimiter = ",", Encoding = 65001, QuoteStyle = QuoteStyle.Csv]'


def tabs(text):
    out = []
    for line in text.strip("\n").split("\n"):
        m = re.match(r"^( {4})+", line)
        if m:
            n = len(m.group(0)) // 4
            line = "\t" * n + line[len(m.group(0)):]
        out.append(line.rstrip())
    return "\n".join(out) + "\n"


def write(rel, text):
    p = DEF / rel
    p.parent.mkdir(parents=True, exist_ok=True)
    p.write_text(tabs(text), encoding="utf-8")


def read_csv(file):
    return f'Csv.Document(File.Contents(DataFolder & "{file}"), {CSV})'


def col(name, dtype, source=None, fmt=None, sort=None, hidden=False, extra=""):
    q = f"'{name}'" if re.search(r"[^A-Za-z0-9_]", name) else name
    lines = [f"    column {q}", f"        dataType: {dtype}"]
    if fmt:
        lines.append(f"        formatString: {fmt}")
    if hidden:
        lines.append("        isHidden")
    lines.append("        summarizeBy: none")
    lines.append(f"        sourceColumn: {source or name}")
    if sort:
        lines.append(f"        sortByColumn: '{sort}'")
    if dtype == "dateTime" and fmt and "h" not in fmt:
        lines += ["", "        annotation UnderlyingDateTimeDataType = Date"]
    if extra:
        lines.append(extra)
    return "\n".join(lines) + "\n"


def partition(table, m):
    body = "\n".join("            " + l for l in m.strip("\n").split("\n"))
    return f"""
    partition {table} = m
        mode: import
        source =
{body}

    annotation PBI_ResultType = Table
"""


# ---------------------------------------------------------------- model
write("model.tmdl", """
model Model
    culture: en-GB
    defaultPowerBIDataSourceVersion: powerBI_V3
    discourageImplicitMeasures
    sourceQueryCulture: en-GB
    valueFilterBehavior: independent
    dataAccessOptions
        legacyRedirects
        returnErrorValuesAsNull

annotation __PBI_TimeIntelligenceEnabled = 0

annotation PBI_QueryOrder = ["DataFolder","Zip","OrderItemStats","CustomerStats","OrderReviews","Orders","Items","Reviews","Customers","Sellers","Categories","Products","Payments"]

annotation PBI_ProTooling = ["DevMode"]

ref table Metrics
ref table Orders
ref table Items
ref table Reviews
ref table Customers
ref table Sellers
ref table Products
ref table Categories
ref table Payments
ref table Date
ref table 'Handover fix'
""")

# ---------------------------------------------------------------- shared queries
write("expressions.tmdl", f"""
/// Folder holding the nine Olist CSV files from Kaggle, ending with a backslash.
expression DataFolder = "D:\\Olist\\" meta [IsParameterQuery = true, Type = "Text", IsParameterQueryRequired = true]

    annotation PBI_ResultType = Text

/// Average position of each postcode prefix. Points outside Brazil's bounding box are dropped.
expression Zip =
        let
            Source = {read_csv("olist_geolocation_dataset.csv")},
            Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
            Kept = Table.SelectColumns(Headers, {{"geolocation_zip_code_prefix", "geolocation_lat", "geolocation_lng"}}),
            Types = Table.TransformColumnTypes(Kept, {{{{"geolocation_lat", type number}}, {{"geolocation_lng", type number}}}}, "en-US"),
            InBrazil = Table.SelectRows(Types, each [geolocation_lat] >= -34 and [geolocation_lat] <= 5.5 and [geolocation_lng] >= -74 and [geolocation_lng] <= -34),
            Grouped = Table.Group(InBrazil, {{"geolocation_zip_code_prefix"}}, {{{{"lat", each List.Average([geolocation_lat]), type number}}, {{"lng", each List.Average([geolocation_lng]), type number}}}})
        in
            Grouped

    annotation PBI_ResultType = Table

/// One row per order: items, sellers, latest courier handover deadline, longest customer-to-seller distance, and whether every seller is in the customer's state.
expression OrderItemStats =
        let
            Items = Table.TransformColumnTypes(Table.PromoteHeaders({read_csv("olist_order_items_dataset.csv")}, [PromoteAllScalars = true]), {{{{"shipping_limit_date", type datetime}}}}, "en-US"),
            Sellers = Table.PromoteHeaders({read_csv("olist_sellers_dataset.csv")}, [PromoteAllScalars = true]),
            Customers = Table.PromoteHeaders({read_csv("olist_customers_dataset.csv")}, [PromoteAllScalars = true]),
            Orders = Table.SelectColumns(Table.PromoteHeaders({read_csv("olist_orders_dataset.csv")}, [PromoteAllScalars = true]), {{"order_id", "customer_id"}}),
            ZipTable = Table.Buffer(Zip),
            OrderPlace = Table.ExpandTableColumn(Table.NestedJoin(Orders, {{"customer_id"}}, Customers, {{"customer_id"}}, "c", JoinKind.LeftOuter), "c", {{"customer_zip_code_prefix", "customer_state"}}),
            OrderGeo = Table.ExpandTableColumn(Table.NestedJoin(OrderPlace, {{"customer_zip_code_prefix"}}, ZipTable, {{"geolocation_zip_code_prefix"}}, "z", JoinKind.LeftOuter), "z", {{"lat", "lng"}}, {{"c_lat", "c_lng"}}),
            ItemSeller = Table.ExpandTableColumn(Table.NestedJoin(Items, {{"seller_id"}}, Sellers, {{"seller_id"}}, "s", JoinKind.LeftOuter), "s", {{"seller_zip_code_prefix", "seller_state"}}),
            ItemGeo = Table.ExpandTableColumn(Table.NestedJoin(ItemSeller, {{"seller_zip_code_prefix"}}, ZipTable, {{"geolocation_zip_code_prefix"}}, "z", JoinKind.LeftOuter), "z", {{"lat", "lng"}}, {{"s_lat", "s_lng"}}),
            WithOrder = Table.ExpandTableColumn(Table.NestedJoin(ItemGeo, {{"order_id"}}, OrderGeo, {{"order_id"}}, "o", JoinKind.LeftOuter), "o", {{"customer_state", "c_lat", "c_lng"}}),
            Km = Table.AddColumn(WithOrder, "km", each
                if [c_lat] = null or [s_lat] = null then null
                else
                    let
                        r = Number.PI / 180,
                        a = Number.Power(Number.Sin(([s_lat] - [c_lat]) * r / 2), 2)
                            + Number.Cos([c_lat] * r) * Number.Cos([s_lat] * r) * Number.Power(Number.Sin(([s_lng] - [c_lng]) * r / 2), 2)
                    in
                        6371 * 2 * Number.Asin(Number.Sqrt(a)), type nullable number),
            Grouped = Table.Group(Km, {{"order_id"}}, {{
                {{"Items in order", each Table.RowCount(_), Int64.Type}},
                {{"Sellers in order", each List.Count(List.Distinct([seller_id])), Int64.Type}},
                {{"Shipping limit", each List.Max([shipping_limit_date]), type nullable datetime}},
                {{"Distance km", each List.Max([km]), type nullable number}},
                {{"Same state", each List.AllTrue(List.Transform(Table.ToRecords(_), (x) => x[seller_state] = x[customer_state])), type logical}}}})
        in
            Grouped

    annotation PBI_ResultType = Table

/// One row per order: how many orders the customer (customer_unique_id) placed, and this order's place in that sequence.
expression CustomerStats =
        let
            Orders = Table.TransformColumnTypes(Table.SelectColumns(Table.PromoteHeaders({read_csv("olist_orders_dataset.csv")}, [PromoteAllScalars = true]), {{"order_id", "customer_id", "order_purchase_timestamp"}}), {{{{"order_purchase_timestamp", type datetime}}}}, "en-US"),
            Customers = Table.PromoteHeaders({read_csv("olist_customers_dataset.csv")}, [PromoteAllScalars = true]),
            Joined = Table.ExpandTableColumn(Table.NestedJoin(Orders, {{"customer_id"}}, Customers, {{"customer_id"}}, "c", JoinKind.LeftOuter), "c", {{"customer_unique_id"}}),
            Grouped = Table.Group(Joined, {{"customer_unique_id"}}, {{{{"rows", each
                let
                    Sorted = Table.Sort(_, {{{{"order_purchase_timestamp", Order.Ascending}}, {{"order_id", Order.Ascending}}}}),
                    Counted = Table.AddColumn(Sorted, "Customer orders", (r) => Table.RowCount(Sorted), Int64.Type)
                in
                    Table.AddIndexColumn(Counted, "Order number", 1, 1, Int64.Type), type table}}}}),
            Expanded = Table.ExpandTableColumn(Grouped, "rows", {{"order_id", "Customer orders", "Order number"}})
        in
            Expanded

    annotation PBI_ResultType = Table

/// Lowest review score for each order.
expression OrderReviews =
        let
            Reviews = Table.TransformColumnTypes(Table.PromoteHeaders({read_csv("olist_order_reviews_dataset.csv")}, [PromoteAllScalars = true]), {{{{"review_score", Int64.Type}}}}, "en-US"),
            Grouped = Table.Group(Reviews, {{"order_id"}}, {{{{"Lowest score", each List.Min([review_score]), Int64.Type}}}})
        in
            Grouped

    annotation PBI_ResultType = Table
""")

# ---------------------------------------------------------------- Orders
orders_m = f"""
let
    Source = {read_csv("olist_orders_dataset.csv")},
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.TransformColumns(Headers, {{}}, each if _ = "" then null else _),
    Types = Table.TransformColumnTypes(Blanks, {{{{"order_purchase_timestamp", type datetime}}, {{"order_delivered_carrier_date", type datetime}}, {{"order_delivered_customer_date", type datetime}}, {{"order_estimated_delivery_date", type datetime}}}}, "en-US"),
    // Delivery is judged on calendar dates: delivered any time on the estimated date counts as on time.
    DaysVs = Table.AddColumn(Types, "Days vs estimate", each
        if [order_status] = "delivered" and [order_delivered_customer_date] <> null and [order_estimated_delivery_date] <> null
        then Duration.Days(Date.From([order_delivered_customer_date]) - Date.From([order_estimated_delivery_date])) else null, Int64.Type),
    Delivery = Table.AddColumn(DaysVs, "Delivery", each if [Days vs estimate] = null then null else if [Days vs estimate] <= 0 then "On time" else "Late", type nullable text),
    Promised = Table.AddColumn(Delivery, "Promised days", each if [Days vs estimate] = null then null else Duration.Days(Date.From([order_estimated_delivery_date]) - Date.From([order_purchase_timestamp])), Int64.Type),
    Actual = Table.AddColumn(Promised, "Actual days", each if [Days vs estimate] = null then null else Duration.Days(Date.From([order_delivered_customer_date]) - Date.From([order_purchase_timestamp])), Int64.Type),
    BandOrder = Table.AddColumn(Actual, "Days band order", each let d = [Days vs estimate] in
        if d = null then null else if d <= -15 then 1 else if d <= -8 then 2 else if d <= -1 then 3 else if d = 0 then 4
        else if d <= 3 then 5 else if d <= 7 then 6 else if d <= 14 then 7 else 8, Int64.Type),
    Band = Table.AddColumn(BandOrder, "Days band", each if [Days band order] = null then null else
        {{"15+ days early", "8-14 days early", "1-7 days early", "On the day", "1-3 days late", "4-7 days late", "8-14 days late", "15+ days late"}}{{[Days band order] - 1}}, type nullable text),
    PurchaseDate = Table.AddColumn(Band, "Purchase date", each Date.From([order_purchase_timestamp]), type date),
    Weekday = Table.AddColumn(PurchaseDate, "Weekday", each Date.ToText(Date.From([order_purchase_timestamp]), "ddd", "en-GB"), type text),
    WeekdayNumber = Table.AddColumn(Weekday, "Weekday number", each Date.DayOfWeek([order_purchase_timestamp], Day.Monday) + 1, Int64.Type),
    Hour = Table.AddColumn(WeekdayNumber, "Hour", each Time.Hour([order_purchase_timestamp]), Int64.Type),
    WithItems = Table.ExpandTableColumn(Table.NestedJoin(Hour, {{"order_id"}}, OrderItemStats, {{"order_id"}}, "i", JoinKind.LeftOuter), "i",
        {{"Items in order", "Sellers in order", "Shipping limit", "Distance km", "Same state"}}),
    BasketOrder = Table.AddColumn(WithItems, "Basket order", each if [Items in order] = null then null else if [Sellers in order] > 1 then 3 else if [Items in order] > 1 then 2 else 1, Int64.Type),
    Basket = Table.AddColumn(BasketOrder, "Basket", each if [Basket order] = null then null else {{"Single item", "One seller, several items", "Several sellers"}}{{[Basket order] - 1}}, type nullable text),
    Handover = Table.AddColumn(Basket, "Handover", each
        if [order_delivered_carrier_date] = null or [Shipping limit] = null then null
        else if [order_delivered_carrier_date] > [Shipping limit] then "Seller missed deadline" else "Seller on time", type nullable text),
    DistanceOrder = Table.AddColumn(Handover, "Distance band order", each let k = [Distance km] in
        if k = null then null else if k < 100 then 1 else if k < 500 then 2 else if k < 1000 then 3 else if k < 2000 then 4 else 5, Int64.Type),
    DistanceBand = Table.AddColumn(DistanceOrder, "Distance band", each if [Distance band order] = null then null else
        {{"Under 100 km", "100-499 km", "500-999 km", "1,000-1,999 km", "2,000 km and over"}}{{[Distance band order] - 1}}, type nullable text),
    SellerLocation = Table.AddColumn(DistanceBand, "Seller location", each if [Same state] = null then null else if [Same state] then "Same state" else "Other state", type nullable text),
    WithCustomer = Table.ExpandTableColumn(Table.NestedJoin(SellerLocation, {{"order_id"}}, CustomerStats, {{"order_id"}}, "c", JoinKind.LeftOuter), "c", {{"Customer orders", "Order number"}}),
    WithReview = Table.ExpandTableColumn(Table.NestedJoin(WithCustomer, {{"order_id"}}, OrderReviews, {{"order_id"}}, "r", JoinKind.LeftOuter), "r", {{"Lowest score"}}),
    ReviewGroup = Table.AddColumn(WithReview, "Review group", each let s = [Lowest score] in if s = null then null else if s <= 2 then "1-2 stars" else if s = 3 then "3 stars" else "4-5 stars", type nullable text),
    Removed = Table.RemoveColumns(ReviewGroup, {{"order_approved_at", "order_delivered_carrier_date", "Shipping limit", "Same state", "Lowest score"}}),
    Typed = Table.TransformColumnTypes(Removed, {{{{"Items in order", Int64.Type}}, {{"Sellers in order", Int64.Type}}, {{"Distance km", type number}}, {{"Customer orders", Int64.Type}}, {{"Order number", Int64.Type}}}})
in
    Typed
"""

write("tables/Orders.tmdl", "table Orders\n"
      + "\n".join([
          col("order_id", "string"), col("customer_id", "string"), col("order_status", "string"),
          col("order_purchase_timestamp", "dateTime", fmt="dd/mm/yyyy hh:nn"),
          col("order_delivered_customer_date", "dateTime", fmt="dd/mm/yyyy hh:nn"),
          col("order_estimated_delivery_date", "dateTime", fmt="dd/mm/yyyy hh:nn"),
          col("Days vs estimate", "int64", fmt="0"), col("Delivery", "string"),
          col("Promised days", "int64", fmt="0"), col("Actual days", "int64", fmt="0"),
          col("Days band", "string", sort="Days band order"), col("Days band order", "int64", fmt="0", hidden=True),
          col("Purchase date", "dateTime", fmt="dd/mm/yyyy"),
          col("Weekday", "string", sort="Weekday number"), col("Weekday number", "int64", fmt="0", hidden=True),
          col("Hour", "int64", fmt="0"),
          col("Items in order", "int64", fmt="0"), col("Sellers in order", "int64", fmt="0"),
          col("Distance km", "double", fmt="#,0"),
          col("Basket", "string", sort="Basket order"), col("Basket order", "int64", fmt="0", hidden=True),
          col("Handover", "string"),
          col("Distance band", "string", sort="Distance band order"), col("Distance band order", "int64", fmt="0", hidden=True),
          col("Seller location", "string"),
          col("Customer orders", "int64", fmt="0"), col("Order number", "int64", fmt="0"),
          col("Review group", "string"),
      ])
      + """
    column 'Delivery group' = COALESCE(Orders[Delivery], IF(Orders[order_status] = "delivered", "Delivered, no date", "Not delivered"))
        dataType: string
        summarizeBy: none
"""
      + partition("Orders", orders_m))

# ---------------------------------------------------------------- Items, Customers, Categories, Products
write("tables/Items.tmdl", "table Items\n" + "\n".join([
    col("order_id", "string"), col("order_item_id", "int64", fmt="0", hidden=True), col("product_id", "string"),
    col("seller_id", "string"), col("price", "double", fmt="#,0.00"), col("freight_value", "double", fmt="#,0.00"),
]) + partition("Items", f"""
let
    Source = {read_csv("olist_order_items_dataset.csv")},
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Kept = Table.RemoveColumns(Headers, {{"shipping_limit_date"}}),
    Types = Table.TransformColumnTypes(Kept, {{{{"order_item_id", Int64.Type}}, {{"price", type number}}, {{"freight_value", type number}}}}, "en-US")
in
    Types
"""))

write("tables/Customers.tmdl", "table Customers\n" + "\n".join([
    col("customer_id", "string"), col("customer_unique_id", "string"), col("customer_zip_code_prefix", "string"),
    col("customer_city", "string"), col("customer_state", "string"),
]) + partition("Customers", f"""
let
    Source = {read_csv("olist_customers_dataset.csv")},
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Headers
"""))

write("tables/Categories.tmdl", "table Categories\n    isHidden\n\n" + "\n".join([
    col("product_category_name", "string"), col("product_category_name_english", "string"),
]) + partition("Categories", f"""
let
    Source = {read_csv("product_category_name_translation.csv")},
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true])
in
    Headers
"""))

write("tables/Products.tmdl", "table Products\n" + "\n".join([
    col("product_id", "string"), col("product_category_name", "string", hidden=True),
    col("product_weight_g", "int64", fmt="#,0"), col("Category", "string"),
]) + partition("Products", f"""
let
    Source = {read_csv("olist_products_dataset.csv")},
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Kept = Table.SelectColumns(Headers, {{"product_id", "product_category_name", "product_weight_g"}}),
    Blanks = Table.TransformColumns(Kept, {{}}, each if _ = "" then null else _),
    Types = Table.TransformColumnTypes(Blanks, {{{{"product_weight_g", Int64.Type}}}}, "en-US"),
    Joined = Table.NestedJoin(Types, {{"product_category_name"}}, Categories, {{"product_category_name"}}, "Translation", JoinKind.LeftOuter),
    Expanded = Table.ExpandTableColumn(Joined, "Translation", {{"product_category_name_english"}}),
    Category = Table.AddColumn(Expanded, "Category", each
        if [product_category_name_english] <> null then Text.Proper(Text.Replace([product_category_name_english], "_", " "))
        else if [product_category_name] <> null then Text.Proper(Text.Replace([product_category_name], "_", " "))
        else "Unknown", type text),
    Removed = Table.RemoveColumns(Category, {{"product_category_name_english"}})
in
    Removed
"""))

# ---------------------------------------------------------------- Sellers (with sales rank for the Pareto curve)
write("tables/Sellers.tmdl", "table Sellers\n" + "\n".join([
    col("seller_id", "string"), col("seller_zip_code_prefix", "string"), col("seller_city", "string"),
    col("seller_state", "string"), col("Seller sales", "double", fmt="#,0"),
    col("Sales rank", "int64", fmt="#,0"), col("Sales percentile", "int64", fmt="0"),
]) + partition("Sellers", f"""
let
    Source = {read_csv("olist_sellers_dataset.csv")},
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Items = Table.TransformColumnTypes(Table.PromoteHeaders({read_csv("olist_order_items_dataset.csv")}, [PromoteAllScalars = true]), {{{{"price", type number}}}}, "en-US"),
    Sales = Table.Group(Items, {{"seller_id"}}, {{{{"Seller sales", each List.Sum([price]), type number}}}}),
    Joined = Table.ExpandTableColumn(Table.NestedJoin(Headers, {{"seller_id"}}, Sales, {{"seller_id"}}, "s", JoinKind.LeftOuter), "s", {{"Seller sales"}}),
    Sorted = Table.Sort(Joined, {{{{"Seller sales", Order.Descending}}, {{"seller_id", Order.Ascending}}}}),
    Ranked = Table.AddIndexColumn(Sorted, "Sales rank", 1, 1, Int64.Type),
    // Percentile 1 = the top 1% of sellers by item sales.
    Percentile = Table.AddColumn(Ranked, "Sales percentile", each Number.RoundUp([Sales rank] / Table.RowCount(Ranked) * 100), Int64.Type)
in
    Percentile
"""))

# ---------------------------------------------------------------- Reviews (with complaint theme)
themes = [
    ("Not received", ["nao receb", "nao chegou", "nao foi entregue", "nao entreg", "ainda nao", "nunca chegou", "nao recebi", "aguardando"]),
    ("Late", ["atras", "demor", "prazo"]),
    ("Wrong or missing item", ["errad", "diferente", "outro produto", "faltou", "falta", "faltando", "incomplet", "veio so", "veio apenas", "nao veio", "somente um", "apenas um", "apenas 1"]),
    ("Damaged or faulty", ["defeit", "quebrad", "danific", "nao funciona", "parou de funcionar", "estragad", "avariad", "amassad", "riscad"]),
    ("Poor quality", ["qualidade", "material", "fraco", "fragil", "pessimo produto", "nao gostei"]),
    ("Refunds and contact", ["devol", "reembols", "estorno", "dinheiro", "atendimento", "contato", "resposta", "cancel", "troca"]),
]
m_themes = "{" + ", ".join('{"%s", {%s}}' % (n, ", ".join(f'"{w}"' for w in ws)) for n, ws in themes) + "}"
accents = "áàâãäéèêëíìîïóòôõöúùûüç", "aaaaaeeeeiiiiooooouuuuc"
m_accents = "{" + ", ".join(f'{{"{a}", "{b}"}}' for a, b in zip(*accents)) + "}"

write("tables/Reviews.tmdl", "table Reviews\n" + "\n".join([
    col("order_id", "string"), col("review_score", "int64", fmt="0"),
    col("Complaint theme", "string", sort="Theme order"), col("Theme order", "int64", fmt="0", hidden=True),
]) + """
    column 'Score group' = SWITCH(TRUE(), Reviews[review_score] <= 2, "Negative (1-2)", Reviews[review_score] = 3, "Neutral (3)", "Positive (4-5)")
        dataType: string
        summarizeBy: none
""" + partition("Reviews", f"""
let
    Source = {read_csv("olist_order_reviews_dataset.csv")},
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Blanks = Table.TransformColumns(Headers, {{}}, each if _ = "" then null else _),
    Types = Table.TransformColumnTypes(Blanks, {{{{"review_score", Int64.Type}}}}, "en-US"),
    // Themes for 1-2 star reviews with a comment: the first theme whose words appear wins.
    // Text is lower-cased and Portuguese accents are removed first, so "Não recebi" matches "nao receb".
    Themes = {m_themes},
    Accents = {m_accents},
    Plain = (t as text) as text => List.Accumulate(Accents, Text.Lower(t), (s, p) => Text.Replace(s, p{{0}}, p{{1}})),
    Theme = Table.AddColumn(Types, "Complaint theme", each
        if [review_score] <= 2 and [review_comment_message] <> null and Text.Trim([review_comment_message]) <> "" then
            let
                t = Plain([review_comment_message]),
                Match = List.First(List.Select(Themes, (th) => List.AnyTrue(List.Transform(th{{1}}, (w) => Text.Contains(t, w)))), null)
            in
                if Match = null then "Other" else Match{{0}}
        else null, type nullable text),
    ThemeNames = List.Transform(Themes, each _{{0}}) & {{"Other"}},
    ThemeOrder = Table.AddColumn(Theme, "Theme order", each if [Complaint theme] = null then null else List.PositionOf(ThemeNames, [Complaint theme]) + 1, Int64.Type),
    Kept = Table.SelectColumns(ThemeOrder, {{"order_id", "review_score", "Complaint theme", "Theme order"}})
in
    Kept
"""))

# ---------------------------------------------------------------- Payments
write("tables/Payments.tmdl", "table Payments\n" + "\n".join([
    col("order_id", "string"), col("payment_type", "string"), col("payment_installments", "int64", fmt="0"),
    col("payment_value", "double", fmt="#,0.00"),
    col("Instalment band", "string", sort="Instalment band order"), col("Instalment band order", "int64", fmt="0", hidden=True),
]) + partition("Payments", f"""
let
    Source = {read_csv("olist_order_payments_dataset.csv")},
    Headers = Table.PromoteHeaders(Source, [PromoteAllScalars = true]),
    Types = Table.TransformColumnTypes(Headers, {{{{"payment_installments", Int64.Type}}, {{"payment_value", type number}}}}, "en-US"),
    BandOrder = Table.AddColumn(Types, "Instalment band order", each let n = [payment_installments] in if n <= 1 then 1 else if n <= 3 then 2 else if n <= 6 then 3 else if n <= 9 then 4 else 5, Int64.Type),
    Band = Table.AddColumn(BandOrder, "Instalment band", each {{"1 (paid in full)", "2-3", "4-6", "7-9", "10 or more"}}{{[Instalment band order] - 1}}, type text),
    Removed = Table.RemoveColumns(Band, {{"payment_sequential"}})
in
    Removed
"""))

# ---------------------------------------------------------------- Date
write("tables/Date.tmdl", """
table Date
    dataCategory: Time

    column Date
        dataType: dateTime
        isKey
        formatString: dd mmm yyyy
        summarizeBy: none
        sourceColumn: [Date]

        annotation UnderlyingDateTimeDataType = Date

    column Month
        dataType: dateTime
        formatString: mmm yyyy
        summarizeBy: none
        sourceColumn: [Month]

        annotation UnderlyingDateTimeDataType = Date

    column Year
        dataType: int64
        formatString: 0
        summarizeBy: none
        sourceColumn: [Year]

    /// Yes for January 2017 to August 2018. 2016 has only 329 orders and September 2018 onwards only a handful, so monthly charts use this range.
    column 'Full months'
        dataType: string
        summarizeBy: none
        sourceColumn: [Full months]

    partition Date = calculated
        mode: import
        source =
                ADDCOLUMNS(
                    CALENDAR(DATE(2016, 9, 1), DATE(2018, 10, 31)),
                    "Month", DATE(YEAR([Date]), MONTH([Date]), 1),
                    "Year", YEAR([Date]),
                    "Full months", IF([Date] >= DATE(2017, 1, 1) && [Date] <= DATE(2018, 8, 31), "Yes", "No")
                )
""")

# ---------------------------------------------------------------- What-if parameter
write("tables/Handover fix.tmdl", """
table 'Handover fix'

    measure 'Handover fix value' = SELECTEDVALUE('Handover fix'[Share fixed], 1)
        formatString: 0%

    column 'Share fixed'
        dataType: double
        formatString: 0%
        summarizeBy: none
        sourceColumn: [Value]

    partition 'Handover fix' = calculated
        mode: import
        source = GENERATESERIES(0, 1, 0.25)
""")

# ---------------------------------------------------------------- relationships
write("relationships.tmdl", """
relationship reviews_orders
    fromColumn: Reviews.order_id
    toColumn: Orders.order_id

relationship items_orders
    fromColumn: Items.order_id
    toColumn: Orders.order_id

relationship payments_orders
    fromColumn: Payments.order_id
    toColumn: Orders.order_id

relationship orders_customers
    crossFilteringBehavior: bothDirections
    fromCardinality: one
    fromColumn: Customers.customer_id
    toColumn: Orders.customer_id

relationship items_products
    fromColumn: Items.product_id
    toColumn: Products.product_id

relationship items_sellers
    fromColumn: Items.seller_id
    toColumn: Sellers.seller_id

relationship products_categories
    fromColumn: Products.product_category_name
    toColumn: Categories.product_category_name

relationship orders_date
    fromColumn: Orders.'Purchase date'
    toColumn: Date.Date
""")

# ---------------------------------------------------------------- measures
CORAL, TEAL, BLUE, GREY, AMBER = "#E4572E", "#2A9D8F", "#2F5D8C", "#8D99AE", "#F3A712"
measures = [
    # (folder, name, format, dax)
    ("Sales", "Item sales", "#,0", "SUM(Items[price])"),
    ("Sales", "Orders count", "#,0", "COUNTROWS(Orders)"),
    ("Sales", "Average item sales per order", "#,0.00", "DIVIDE([Item sales], DISTINCTCOUNT(Items[order_id]))"),
    ("Sales", "Freight share", "0.0%", "DIVIDE(SUM(Items[freight_value]), [Item sales])"),
    ("Sales", "Card payments split", "0%", 'DIVIDE(\n    CALCULATE(COUNTROWS(Payments), Payments[payment_type] = "credit_card", Payments[payment_installments] > 1),\n    CALCULATE(COUNTROWS(Payments), Payments[payment_type] = "credit_card")\n)'),
    ("Sales", "Average payment", "#,0", "AVERAGE(Payments[payment_value])"),
    ("Sales", "Peak day orders", "#,0", "MAXX(VALUES('Date'[Date]), [Orders count])"),
    ("Delivery", "Delivered orders", "#,0", 'CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Delivery] IN {"On time", "Late"}))'),
    ("Delivery", "On-time %", "0.0%", 'DIVIDE(CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Delivery] = "On time")), [Delivered orders])'),
    ("Delivery", "Late orders", "#,0", 'CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Delivery] = "Late"))'),
    ("Delivery", "Late %", "0.0%", "DIVIDE([Late orders], [Delivered orders])"),
    ("Delivery", "Average promised days", "0.0", "AVERAGE(Orders[Promised days])"),
    ("Delivery", "Average actual days", "0.0", "AVERAGE(Orders[Actual days])"),
    ("Delivery", "Median days early", "0", "-MEDIAN(Orders[Days vs estimate])"),
    ("Reviews", "Reviews count", "#,0", "COUNTROWS(Reviews)"),
    ("Reviews", "Low scores", "#,0", "CALCULATE(COUNTROWS(Reviews), KEEPFILTERS(Reviews[review_score] <= 2))"),
    ("Reviews", "Low score %", "0.0%", "DIVIDE([Low scores], [Reviews count])"),
    ("Reviews", "Average score", "0.00", "AVERAGE(Reviews[review_score])"),
    ("Reviews", "Average score, on time", "0.00", 'CALCULATE([Average score], KEEPFILTERS(Orders[Delivery] = "On time"))'),
    ("Reviews", "Average score, late", "0.00", 'CALCULATE([Average score], KEEPFILTERS(Orders[Delivery] = "Late"))'),
    ("Reviews", "Theme share", "0%",
     "DIVIDE(\n    [Reviews count],\n    CALCULATE([Reviews count], REMOVEFILTERS(Reviews[Complaint theme], Reviews[Theme order]), NOT ISBLANK(Reviews[Complaint theme]))\n)"),
    ("Customers", "Customers (unique)", "#,0", "DISTINCTCOUNT(Customers[customer_unique_id])"),
    ("Customers", "Repeat customer %", "0.0%",
     "DIVIDE(\n    COUNTROWS(FILTER(VALUES(Customers[customer_unique_id]), CALCULATE(COUNTROWS(Orders)) > 1)),\n    [Customers (unique)]\n)"),
    ("Customers", "Came back %", "0.0%",
     "DIVIDE(\n    CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Order number] = 1), KEEPFILTERS(Orders[Customer orders] > 1)),\n    CALCULATE(COUNTROWS(Orders), KEEPFILTERS(Orders[Order number] = 1))\n)"),
    ("Customers", "Share of customers", "0.0%",
     "DIVIDE([Customers (unique)], CALCULATE([Customers (unique)], REMOVEFILTERS(Customers)))"),
    ("Sellers", "Sellers count", "#,0", "COUNTROWS(Sellers)"),
    ("Sellers", "Share of item sales", "0.0%", "DIVIDE([Item sales], CALCULATE([Item sales], REMOVEFILTERS(Sellers)))"),
    ("Sellers", "Cumulative sales share", "0%",
     "VAR p = MAX(Sellers[Sales percentile])\nRETURN\n    DIVIDE(\n        CALCULATE([Item sales], REMOVEFILTERS(Sellers), Sellers[Sales percentile] <= p),\n        CALCULATE([Item sales], REMOVEFILTERS(Sellers))\n    )"),
    ("Sellers", "Top 10% sellers share", "0%",
     "DIVIDE(CALCULATE([Item sales], Sellers[Sales percentile] <= 10), CALCULATE([Item sales], REMOVEFILTERS(Sellers)))"),
    ("Sellers", "Seller orders", "#,0", "DISTINCTCOUNT(Items[order_id])"),
    ("Sellers", "Seller low score %", "0%",
     "// Sellers with 50 or more orders. Reviews reach sellers through the order's items.\nIF([Seller orders] >= 50, CALCULATE([Low score %], CROSSFILTER(Items[order_id], Orders[order_id], Both)))"),
    ("Sellers", "Missed handover share of late", "0%",
     'DIVIDE(CALCULATE([Late orders], KEEPFILTERS(Orders[Handover] = "Seller missed deadline")), CALCULATE([Late orders], NOT ISBLANK(Orders[Handover])))'),
    ("What if", "Missed handover orders", "#,0", 'CALCULATE([Delivered orders], KEEPFILTERS(Orders[Handover] = "Seller missed deadline"))'),
    ("What if", "Late % missed handover", "0.0%", 'CALCULATE([Late %], KEEPFILTERS(Orders[Handover] = "Seller missed deadline"))'),
    ("What if", "Late % handover met", "0.0%", 'CALCULATE([Late %], KEEPFILTERS(Orders[Handover] = "Seller on time"))'),
    ("What if", "Late orders avoided", "#,0",
     "// Assumes orders with a missed handover would be late as often as other orders if the seller had met the deadline.\n[Missed handover orders] * ([Late % missed handover] - [Late % handover met]) * [Handover fix value]"),
    ("What if", "Low reviews avoided", "#,0",
     '// Assumes each late order avoided gets low reviews as often as on-time orders do.\n[Late orders avoided]\n    * (CALCULATE([Low score %], KEEPFILTERS(Orders[Delivery] = "Late")) - CALCULATE([Low score %], KEEPFILTERS(Orders[Delivery] = "On time")))'),
    ("What if", "Late orders avoided %", "0%", 'DIVIDE([Late orders avoided], CALCULATE([Late orders], NOT ISBLANK(Orders[Handover])))'),
    # Text for KPI tiles
    ("Labels", "KPI item sales", None, '"R$" & FORMAT([Item sales] / 1000000, "0.0") & "m"'),
    ("Labels", "KPI orders", None, 'FORMAT([Orders count], "#,0")'),
    ("Labels", "KPI customers", None, 'FORMAT([Customers (unique)], "#,0")'),
    ("Labels", "KPI on time", None, 'FORMAT([On-time %], "0.0%")'),
    ("Labels", "KPI average score", None, 'FORMAT([Average score], "0.00") & " / 5"'),
    ("Labels", "KPI came back", None, 'FORMAT([Repeat customer %], "0.0%")'),
    ("Labels", "KPI promised days", None, 'FORMAT([Average promised days], "0.0") & " days"'),
    ("Labels", "KPI actual days", None, 'FORMAT([Average actual days], "0.0") & " days"'),
    ("Labels", "KPI days early", None, 'FORMAT([Median days early], "0") & " days"'),
    ("Labels", "KPI score on time", None, 'FORMAT([Average score, on time], "0.00") & " / 5"'),
    ("Labels", "KPI score late", None, 'FORMAT([Average score, late], "0.00") & " / 5"'),
    ("Labels", "KPI missed handover share", None, 'FORMAT([Missed handover share of late], "0%")'),
    ("Labels", "KPI days same state", None, 'FORMAT(CALCULATE([Average actual days], KEEPFILTERS(Orders[Seller location] = "Same state")), "0.0") & " days"'),
    ("Labels", "KPI days other state", None, 'FORMAT(CALCULATE([Average actual days], KEEPFILTERS(Orders[Seller location] = "Other state")), "0.0") & " days"'),
    ("Labels", "KPI late avoided", None, 'FORMAT([Late orders avoided], "#,0")'),
    ("Labels", "KPI low avoided", None, 'FORMAT([Low reviews avoided], "#,0")'),
    # Colours, used for conditional formatting
    ("Colours", "Colour days band", None, f'IF(MAX(Orders[Days band order]) >= 5, "{CORAL}", "{TEAL}")'),
    ("Colours", "Colour late month", None, f'IF([Late %] > 0.1, "{CORAL}", "{GREY}")'),
    ("Colours", "Colour freight", None, f'IF([Freight share] > 0.2, "{CORAL}", "{BLUE}")'),
    ("Colours", "Colour handover", None, f'IF(MAX(Orders[Handover]) = "Seller missed deadline", "{CORAL}", "{TEAL}")'),
    ("Colours", "Colour basket", None, f'SWITCH(MAX(Orders[Basket order]), 3, "{CORAL}", 2, "{AMBER}", "{TEAL}")'),
    ("Colours", "Colour review group", None, f'SWITCH(MAX(Orders[Review group]), "1-2 stars", "{CORAL}", "3 stars", "{GREY}", "{TEAL}")'),
    ("Colours", "Colour heat", None,
     "VAR v = [Orders count]\nVAR peak = MAXX(ALLSELECTED(Orders[Weekday], Orders[Hour]), [Orders count])\nVAR r = DIVIDE(v, peak)\nRETURN\n    SWITCH(TRUE(), r >= 0.85, \"#1F3F66\", r >= 0.7, \"#2F5D8C\", r >= 0.55, \"#5C82AE\", r >= 0.4, \"#8EAACB\", r >= 0.2, \"#C4D3E5\", \"#EEF2F7\")"),
    ("Colours", "Colour heat text", None, 'IF(DIVIDE([Orders count], MAXX(ALLSELECTED(Orders[Weekday], Orders[Hour]), [Orders count])) >= 0.55, "#FFFFFF", "#172033")'),
]

lines = ["table Metrics", ""]
for folder, name, fmt, dax in measures:
    q = f"'{name}'"
    if "\n" in dax:
        lines.append(f"    measure {q} =")
        lines += ["            " + l for l in dax.split("\n")]
    else:
        lines.append(f"    measure {q} = {dax}")
    if fmt:
        lines.append(f"        formatString: {fmt}")
    lines.append(f"        displayFolder: {folder}")
    lines.append("")
lines += [
    "    column Value",
    "        dataType: string",
    "        isHidden",
    "        summarizeBy: none",
    "        sourceColumn: [Value]",
    "",
    "    partition Metrics = calculated",
    "        mode: import",
    '        source = ROW("Value", "")',
]
# tabs() converts 4-space groups; DAX continuation lines use 4-space indents too, which is fine.
write("tables/Metrics.tmdl", "\n".join(lines))
print("model written")
