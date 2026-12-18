"""Generate the Power BI Project (olist-dashboard.pbip) as plain-text files.

Run:  .venv\\Scripts\\python scripts\\build_pbip.py
Then open powerbi\\olist-dashboard.pbip in Power BI Desktop and click Refresh.

It writes: the semantic model (TMDL: tables, Power Query steps, relationships, DAX
measures) and a 4-page report (PBIR JSON). It also rewrites powerbi/measures.dax.
"""
import json
import shutil
import uuid
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "powerbi"
SM = OUT / "olist-dashboard.SemanticModel"
RP = OUT / "olist-dashboard.Report"
DATA = str(ROOT / "data" / "raw")
T = "\t"


def guid():
    return str(uuid.uuid4())


def hexid():
    return uuid.uuid4().hex[:20]


def write(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


# --------------------------------------------------------------------------- measures
MEASURES = [
    # name, dax, format
    ("Total Revenue", "SUM ( OrderItems[price] )", "#,0.00"),
    ("Total Freight", "SUM ( OrderItems[freight_value] )", "#,0.00"),
    ("Total Payments", "SUM ( Payments[payment_value] )", "#,0.00"),
    ("Total Orders", "DISTINCTCOUNT ( Orders[order_id] )", "#,0"),
    ("Items Sold", "COUNTROWS ( OrderItems )", "#,0"),
    ("Avg Order Value", "DIVIDE ( [Total Revenue], [Total Orders] )", "#,0.00"),
    ("Avg Item Price", "AVERAGE ( OrderItems[price] )", "#,0.00"),
    ("Freight %", "DIVIDE ( [Total Freight], [Total Revenue] )", "0.0%"),
    ("Customers", "DISTINCTCOUNT ( Customers[customer_unique_id] )", "#,0"),
    ("Avg Delivery Days",
     "AVERAGEX (\n    FILTER ( Orders, NOT ISBLANK ( Orders[order_delivered_customer_date] ) ),\n"
     "    INT ( Orders[order_delivered_customer_date] - Orders[order_purchase_timestamp] )\n)", "0.00"),
    ("On-time Delivery %",
     "VAR Delivered = FILTER ( Orders, NOT ISBLANK ( Orders[order_delivered_customer_date] ) )\nRETURN\n"
     "    DIVIDE (\n        COUNTROWS ( FILTER ( Delivered, Orders[order_delivered_customer_date] <= "
     "Orders[order_estimated_delivery_date] ) ),\n        COUNTROWS ( Delivered )\n    )", "0.0%"),
    ("Avg Review Score", "AVERAGE ( Reviews[review_score] )", "0.00"),
    ("Revenue LY", "CALCULATE ( [Total Revenue], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )", "#,0.00"),
    ("Revenue YoY %", "IF (\n    HASONEVALUE ( 'Date'[Year] ),\n    DIVIDE ( [Total Revenue] - [Revenue LY], [Revenue LY] )\n)", "0.0%"),
    ("Revenue LM", "CALCULATE ( [Total Revenue], DATEADD ( 'Date'[Date], -1, MONTH ) )", "#,0.00"),
    ("Revenue MoM %", "IF (\n    HASONEVALUE ( 'Date'[YearMonth] ),\n    DIVIDE ( [Total Revenue] - [Revenue LM], [Revenue LM] )\n)", "0.0%"),
    ("Revenue YTD", "TOTALYTD ( [Total Revenue], 'Date'[Date] )", "#,0.00"),
    ("Running Total Revenue",
     "CALCULATE ( [Total Revenue], FILTER ( ALL ( 'Date' ), 'Date'[Date] <= MAX ( 'Date'[Date] ) ) )", "#,0.00"),
    ("Repeat Customer %",
     "VAR PerCustomer =\n    ADDCOLUMNS (\n        VALUES ( Customers[customer_unique_id] ),\n"
     "        \"@n\", CALCULATE ( DISTINCTCOUNT ( Orders[order_id] ) )\n    )\nRETURN\n"
     "    DIVIDE ( COUNTROWS ( FILTER ( PerCustomer, [@n] > 1 ) ), COUNTROWS ( PerCustomer ) )", "0.0%"),
    ("Category Rank", "RANKX ( ALL ( Products[category_en] ), [Total Revenue], , DESC, DENSE )", "0"),
    ("Revenue Top 10 Category", "IF ( [Category Rank] <= 10, [Total Revenue] )", "#,0.00"),
    # Month charts use these: Sep and Oct 2018 hold only 20 orders, so they are left blank.
    ("Revenue (Monthly)", "IF ( MAX ( 'Date'[Date] ) <= DATE ( 2018, 8, 31 ), [Total Revenue] )", "#,0.00"),
    ("Orders (Monthly)", "IF ( MAX ( 'Date'[Date] ) <= DATE ( 2018, 8, 31 ), [Total Orders] )", "#,0"),
    ("On-time % (Monthly)", "IF ( MAX ( 'Date'[Date] ) <= DATE ( 2018, 8, 31 ), [On-time Delivery %] )", "0.0%"),
    ("Selected Metric",
     "SWITCH (\n    SELECTEDVALUE ( MetricSwitch[Metric], \"Revenue\" ),\n    \"Revenue\", [Total Revenue],\n"
     "    \"Orders\", [Total Orders],\n    \"Avg Order Value\", [Avg Order Value]\n)", "#,0.00"),
]

DELAY_BUCKET = (
    "VAR d = Orders[order_delivered_customer_date] - Orders[order_estimated_delivery_date]\n"
    "RETURN\n    SWITCH (\n        TRUE (),\n        ISBLANK ( Orders[order_delivered_customer_date] ), \"Not delivered\",\n"
    "        d <= 0, \"On time\",\n        d <= 7, \"1-7 days late\",\n        \"8+ days late\"\n    )"
)


def q(name):
    return f"'{name}'" if any(c in name for c in " %-") else name


def indent(text, n):
    return "\n".join(T * n + line for line in text.split("\n"))


def measure_tmdl(name, dax, fmt):
    return (f"{T}measure {q(name)} =\n{indent(dax, 3)}\n{T*2}formatString: {fmt}\n"
            f"{T*2}lineageTag: {guid()}\n\n")


def column(name, dtype, summarize="none", fmt=None, extra=""):
    s = f"{T}column {q(name)}\n{T*2}dataType: {dtype}\n"
    if fmt:
        s += f"{T*2}formatString: {fmt}\n"
    s += f"{T*2}lineageTag: {guid()}\n{T*2}summarizeBy: {summarize}\n{T*2}sourceColumn: {name}\n{extra}\n"
    return s


def table(name, columns, m, measures="", extra_header="", calc_columns=""):
    return (f"table {q(name)}\n{T}lineageTag: {guid()}\n{extra_header}\n{measures}{columns}{calc_columns}"
            f"{T}partition {q(name)} = m\n{T*2}mode: import\n{T*2}source =\n{indent(m, 4)}\n\n")


def csv(file, cols=None):
    """Return (list of Power Query steps, name of the last step)."""
    steps = [f'Source = Csv.Document(File.Contents(DataFolder & "\\{file}"), '
             '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv])',
             "Promoted = Table.PromoteHeaders(Source, [PromoteAllScalars=true])"]
    last = "Promoted"
    if cols:
        steps.append("Selected = Table.SelectColumns(Promoted, {" + ", ".join(f'"{c}"' for c in cols) + "})")
        last = "Selected"
    return steps, last


def typed(prev, types):
    pairs = ", ".join("{" + f'"{c}", {t}' + "}" for c, t in types)
    return f'Typed = Table.TransformColumnTypes({prev}, {{{pairs}}}, "en-US")'


def mq(steps, final):
    return "let\n" + ",\n".join("    " + x for x in steps) + f"\nin\n    {final}"


def build_model():
    # ---- expressions
    write(SM / "definition" / "expressions.tmdl",
          f'expression DataFolder = "{DATA}" meta [IsParameterQuery=true, Type="Text", IsParameterQueryRequired=true]\n'
          f"{T}lineageTag: {guid()}\n")

    # ---- Orders (hosts the measures)
    dts = ["order_purchase_timestamp", "order_approved_at", "order_delivered_carrier_date",
           "order_delivered_customer_date", "order_estimated_delivery_date"]
    steps, last = csv("olist_orders_dataset.csv")
    steps += [typed(last, [(c, "type datetime") for c in dts]),
              'AddDate = Table.AddColumn(Typed, "PurchaseDate", each DateTime.Date([order_purchase_timestamp]), type date)']
    m = mq(steps, "AddDate")
    cols = (column("order_id", "string") + column("customer_id", "string") + column("order_status", "string")
            + "".join(column(c, "dateTime", fmt="General Date") for c in dts)
            + column("PurchaseDate", "dateTime", fmt="Short Date"))
    calc = (f"{T}column 'Delay Bucket' =\n{indent(DELAY_BUCKET, 3)}\n{T*2}dataType: string\n"
            f"{T*2}lineageTag: {guid()}\n{T*2}summarizeBy: none\n\n")
    ms = "".join(measure_tmdl(*x) for x in MEASURES)
    write(SM / "definition" / "tables" / "Orders.tmdl", table("Orders", cols, m, ms, calc_columns=calc))

    def simple(name, file, sel, types, string_cols, num_cols=(), extra_cols=""):
        steps, last = csv(file, sel)
        steps.append(typed(last, types))
        cs = "".join(column(c, "string") for c in string_cols)
        cs += "".join(column(c, "double", summarize="sum") for c in num_cols) + extra_cols
        write(SM / "definition" / "tables" / f"{name}.tmdl", table(name, cs, mq(steps, "Typed")))

    simple("OrderItems", "olist_order_items_dataset.csv",
           ["order_id", "order_item_id", "product_id", "seller_id", "price", "freight_value"],
           [("order_item_id", "Int64.Type"), ("price", "type number"), ("freight_value", "type number")],
           ["order_id", "product_id", "seller_id"], ["price", "freight_value"],
           extra_cols=column("order_item_id", "int64"))
    simple("Payments", "olist_order_payments_dataset.csv",
           ["order_id", "payment_type", "payment_installments", "payment_value"],
           [("payment_installments", "Int64.Type"), ("payment_value", "type number")],
           ["order_id", "payment_type"], ["payment_value"],
           extra_cols=column("payment_installments", "int64"))
    simple("Reviews", "olist_order_reviews_dataset.csv", ["review_id", "order_id", "review_score"],
           [("review_score", "Int64.Type")], ["review_id", "order_id"],
           extra_cols=column("review_score", "int64", summarize="average"))
    simple("Customers", "olist_customers_dataset.csv",
           ["customer_id", "customer_unique_id", "customer_city", "customer_state"],
           [("customer_city", "type text"), ("customer_state", "type text")],
           ["customer_id", "customer_unique_id", "customer_city", "customer_state"])
    simple("Sellers", "olist_sellers_dataset.csv", ["seller_id", "seller_city", "seller_state"],
           [("seller_city", "type text")], ["seller_id", "seller_city", "seller_state"])

    # ---- Products (joins English category names)
    steps, last = csv("olist_products_dataset.csv", ["product_id", "product_category_name"])
    steps += [
        'NamesSrc = Csv.Document(File.Contents(DataFolder & "\\product_category_name_translation.csv"), '
        '[Delimiter=",", Encoding=65001, QuoteStyle=QuoteStyle.Csv])',
        "Names = Table.PromoteHeaders(NamesSrc, [PromoteAllScalars=true])",
        f'Joined = Table.NestedJoin({last}, {{"product_category_name"}}, Names, {{"product_category_name"}}, "n", JoinKind.LeftOuter)',
        'Expanded = Table.ExpandTableColumn(Joined, "n", {"product_category_name_english"}, {"category_en0"})',
        'Filled = Table.AddColumn(Expanded, "category_en", each if [category_en0] <> null then [category_en0] '
        'else if [product_category_name] <> null then [product_category_name] else "unknown", type text)',
        'Final = Table.SelectColumns(Filled, {"product_id", "category_en"})']
    m = mq(steps, "Final")
    write(SM / "definition" / "tables" / "Products.tmdl",
          table("Products", column("product_id", "string") + column("category_en", "string"), m))

    # ---- States (27 rows, average position per state, used for the scatter / maps)
    steps, last = csv("olist_geolocation_dataset.csv", ["geolocation_lat", "geolocation_lng", "geolocation_state"])
    steps += [typed(last, [("geolocation_lat", "type number"), ("geolocation_lng", "type number")]),
              'Grouped = Table.Group(Typed, {"geolocation_state"}, {{"Avg Lat", each List.Average([geolocation_lat]), type number}, '
              '{"Avg Lng", each List.Average([geolocation_lng]), type number}})']
    m = mq(steps, "Grouped")
    write(SM / "definition" / "tables" / "States.tmdl",
          table("States", column("geolocation_state", "string")
                + column("Avg Lat", "double") + column("Avg Lng", "double"), m))

    # ---- Date
    m = ("let\n"
         "    Dates = List.Dates(#date(2016, 9, 1), Duration.Days(#date(2018, 10, 31) - #date(2016, 9, 1)) + 1, #duration(1, 0, 0, 0)),\n"
         '    T = Table.FromList(Dates, Splitter.SplitByNothing(), {"Date"}, null, ExtraValues.Error),\n'
         '    Typed = Table.TransformColumnTypes(T, {{"Date", type date}}),\n'
         '    Y = Table.AddColumn(Typed, "Year", each Date.Year([Date]), Int64.Type),\n'
         '    M = Table.AddColumn(Y, "MonthNo", each Date.Month([Date]), Int64.Type),\n'
         '    N = Table.AddColumn(M, "Month", each Date.ToText([Date], "MMM"), type text),\n'
         '    YM = Table.AddColumn(N, "YearMonth", each Date.ToText([Date], "yyyy-MM"), type text)\n'
         "in\n    YM")
    cols = (column("Date", "dateTime", fmt="Short Date", extra=f"{T*2}isKey\n")
            + column("Year", "int64") + column("MonthNo", "int64") + column("Month", "string")
            + column("YearMonth", "string"))
    write(SM / "definition" / "tables" / "Date.tmdl",
          table("Date", cols, m, extra_header=f"{T}dataCategory: Time\n"))

    # ---- MetricSwitch
    m = 'let\n    Source = #table(type table [Metric = text], {{"Revenue"}, {"Orders"}, {"Avg Order Value"}})\nin\n    Source'
    write(SM / "definition" / "tables" / "MetricSwitch.tmdl",
          table("MetricSwitch", column("Metric", "string"), m))

    # ---- relationships (from = many side, to = one side)
    rels = [("OrderItems.order_id", "Orders.order_id"), ("Payments.order_id", "Orders.order_id"),
            ("Reviews.order_id", "Orders.order_id"), ("Orders.customer_id", "Customers.customer_id"),
            ("OrderItems.product_id", "Products.product_id"), ("OrderItems.seller_id", "Sellers.seller_id"),
            ("Orders.PurchaseDate", "Date.Date"), ("Customers.customer_state", "States.geolocation_state")]
    write(SM / "definition" / "relationships.tmdl",
          "".join(f"relationship {guid()}\n{T}fromColumn: {a}\n{T}toColumn: {b}\n\n" for a, b in rels))

    refs = "".join(f"ref table {t}\n" for t in
                   ["Orders", "OrderItems", "Payments", "Reviews", "Customers", "Sellers", "Products",
                    "States", "Date", "MetricSwitch"])
    write(SM / "definition" / "model.tmdl",
          f"model Model\n{T}culture: en-US\n{T}defaultPowerBIDataSourceVersion: powerBI_V3\n"
          f"{T}discourageImplicitMeasures\n\nref expression DataFolder\n\n{refs}")
    write(SM / "definition" / "database.tmdl", "database\n\tcompatibilityLevel: 1600\n")
    write(SM / "definition.pbism", json.dumps({"version": "4.0", "settings": {}}, indent=2))

    # measures.dax for the README / copy-paste use
    out = "// Generated by scripts/build_pbip.py. Table names match the model.\n\n"
    for n, d, _ in MEASURES:
        out += f"{n} =\n{indent(d, 1).replace(T, '    ')}\n\n"
    out += f"// Calculated column on Orders\nDelay Bucket =\n{indent(DELAY_BUCKET, 1).replace(T, '    ')}\n"
    write(OUT / "measures.dax", out)


# --------------------------------------------------------------------------- report
BASE = "https://developer.microsoft.com/json-schemas/fabric/item/report/definition"


def col(table_, prop):
    return {"Column": {"Expression": {"SourceRef": {"Entity": table_}}, "Property": prop}}


def meas(prop, table_="Orders"):
    return {"Measure": {"Expression": {"SourceRef": {"Entity": table_}}, "Property": prop}}


def proj(field, active=False):
    kind = "Column" if "Column" in field else "Measure"
    f = field[kind]
    p = {"field": field, "queryRef": f"{f['Expression']['SourceRef']['Entity']}.{f['Property']}"}
    if active:
        p["active"] = True
    return p


def visual(vtype, title, x, y, w, h, roles, sort=None):
    qs = {role: {"projections": [proj(f) for f in fields]} for role, fields in roles.items()}
    q_ = {"queryState": qs}
    if sort is not None:
        q_["sortDefinition"] = {"sort": [{"field": sort, "direction": "Descending"}]}
    v = {"visualType": vtype, "query": q_, "drillFilterOtherVisuals": True}
    if vtype == "card":
        v["objects"] = {"labels": [{"properties": {"fontSize": {"expr": {"Literal": {"Value": "24D"}}}}}]}
    if title:
        v["visualContainerObjects"] = {"title": [{"properties": {
            "text": {"expr": {"Literal": {"Value": f"'{title}'"}}}}}]}
    return {"$schema": f"{BASE}/visualContainer/2.0.0/schema.json", "name": hexid(),
            "position": {"x": x, "y": y, "z": 0, "height": h, "width": w}, "visual": v}


def card(title, m_, x, y, w=200, h=95):
    return visual("card", title, x, y, w, h, {"Values": [m_]})


def slicer(title, f, x, y, w=200, h=120):
    return visual("slicer", title, x, y, w, h, {"Values": [f]})


YEAR = col("Date", "Year")
STATE = col("Customers", "customer_state")
CAT = col("Products", "category_en")
REV = meas("Total Revenue")

PAGES = [
    ("Executive Overview", [
        card("Revenue", REV, 20, 20), card("Orders", meas("Total Orders"), 230, 20),
        card("Avg order value", meas("Avg Order Value"), 440, 20),
        card("Avg review score", meas("Avg Review Score"), 650, 20),
        card("On-time delivery %", meas("On-time Delivery %"), 860, 20),
        slicer("Year", YEAR, 1080, 20, 180, 140),
        visual("lineChart", "Revenue by month", 20, 125, 780, 285,
               {"Category": [col("Date", "YearMonth")], "Y": [meas("Revenue (Monthly)")]}),
        visual("barChart", "Top 10 categories by revenue", 20, 420, 620, 285,
               {"Category": [CAT], "Y": [meas("Revenue Top 10 Category")]}, sort=meas("Revenue Top 10 Category")),
        visual("barChart", "Revenue by state", 650, 420, 610, 285,
               {"Category": [STATE], "Y": [REV]}, sort=REV),
        slicer("State", STATE, 1080, 170, 180, 240),
        visual("lineChart", "Running total revenue", 810, 125, 260, 285,
               {"Category": [col("Date", "YearMonth")], "Y": [meas("Running Total Revenue")]}),
    ]),
    ("Customers & Geography", [
        card("Customers", meas("Customers"), 20, 20), card("Repeat customer %", meas("Repeat Customer %"), 230, 20),
        card("Total payments", meas("Total Payments"), 440, 20), card("Orders", meas("Total Orders"), 650, 20),
        slicer("Year", YEAR, 1080, 20, 180, 140),
        visual("barChart", "Orders by state", 20, 125, 620, 285,
               {"Category": [STATE], "Y": [meas("Total Orders")]}, sort=meas("Total Orders")),
        visual("donutChart", "Payment method share", 650, 125, 420, 285,
               {"Category": [col("Payments", "payment_type")], "Y": [meas("Total Payments")]}),
        visual("barChart", "Top cities by customers", 20, 420, 620, 285,
               {"Category": [col("Customers", "customer_city")], "Y": [meas("Customers")]}, sort=meas("Customers")),
        visual("lineChart", "Orders by month", 650, 420, 610, 285,
               {"Category": [col("Date", "YearMonth")], "Y": [meas("Orders (Monthly)")]}),
        slicer("State", STATE, 1080, 170, 180, 240),
    ]),
    ("Delivery & Satisfaction", [
        card("On-time delivery %", meas("On-time Delivery %"), 20, 20),
        card("Avg delivery days", meas("Avg Delivery Days"), 230, 20),
        card("Avg review score", meas("Avg Review Score"), 440, 20),
        slicer("Year", YEAR, 1080, 20, 180, 140),
        visual("columnChart", "Orders by delivery delay", 20, 125, 520, 285,
               {"Category": [col("Orders", "Delay Bucket")], "Y": [meas("Total Orders")]}),
        visual("scatterChart", "Delivery days vs review score by state", 550, 125, 520, 285,
               {"Category": [STATE], "X": [meas("Avg Delivery Days")], "Y": [meas("Avg Review Score")],
                "Size": [meas("Total Orders")]}),
        visual("lineChart", "On-time % by month", 20, 420, 620, 285,
               {"Category": [col("Date", "YearMonth")], "Y": [meas("On-time % (Monthly)")]}),
        visual("barChart", "Avg delivery days by state", 650, 420, 610, 285,
               {"Category": [STATE], "Y": [meas("Avg Delivery Days")]}, sort=meas("Avg Delivery Days")),
        slicer("State", STATE, 1080, 170, 180, 240),
    ]),
    ("Sellers & Products", [
        card("Items sold", meas("Items Sold"), 20, 20), card("Freight % of revenue", meas("Freight %"), 230, 20),
        card("Avg item price", meas("Avg Item Price"), 440, 20), card("Revenue", REV, 650, 20),
        slicer("Year", YEAR, 1080, 20, 180, 140),
        visual("treemap", "Revenue by category", 20, 125, 620, 285,
               {"Group": [CAT], "Values": [REV]}),
        visual("tableEx", "Top sellers", 650, 125, 420, 580,
               {"Values": [col("Sellers", "seller_id"), col("Sellers", "seller_city"), REV, meas("Items Sold")]},
               sort=REV),
        visual("scatterChart", "Price vs volume by category", 20, 420, 620, 285,
               {"Category": [CAT], "X": [meas("Items Sold")], "Y": [meas("Avg Item Price")], "Size": [REV]}),
        slicer("Category", CAT, 1080, 170, 180, 535),
    ]),
]


def build_report():
    shutil.rmtree(RP, ignore_errors=True)
    write(OUT / "olist-dashboard.pbip", json.dumps(
        {"version": "1.0", "artifacts": [{"report": {"path": "olist-dashboard.Report"}}],
         "settings": {"enableAutoRecovery": True}}, indent=2))
    write(RP / "definition.pbir", json.dumps(
        {"version": "4.0", "datasetReference": {"byPath": {"path": "../olist-dashboard.SemanticModel"}}}, indent=2))
    d = RP / "definition"
    write(d / "version.json", json.dumps(
        {"$schema": f"{BASE}/versionMetadata/1.0.0/schema.json", "version": "2.0.0"}, indent=2))
    write(d / "report.json", json.dumps(
        {"$schema": f"{BASE}/report/3.0.0/schema.json",
         "themeCollection": {"baseTheme": {"name": "CY24SU10", "reportVersionAtImport": {"visual": "2.0.0", "report": "3.0.0", "page": "2.0.0"},
                                           "type": "SharedResources"}}}, indent=2))
    names = []
    for title, visuals in PAGES:
        pid = hexid()
        names.append(pid)
        write(d / "pages" / pid / "page.json", json.dumps(
            {"$schema": f"{BASE}/page/2.0.0/schema.json", "name": pid, "displayName": title,
             "displayOption": "FitToPage", "height": 720, "width": 1280}, indent=2))
        for v in visuals:
            write(d / "pages" / pid / "visuals" / v["name"] / "visual.json", json.dumps(v, indent=2))
    write(d / "pages" / "pages.json", json.dumps(
        {"$schema": f"{BASE}/pagesMetadata/1.0.0/schema.json", "pageOrder": names,
         "activePageName": names[0]}, indent=2))


if __name__ == "__main__":
    shutil.rmtree(SM / "definition", ignore_errors=True)
    build_model()
    build_report()
    print("Wrote", OUT / "olist-dashboard.pbip")
