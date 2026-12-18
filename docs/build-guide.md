# Build guide: Olist dashboard in Power BI Desktop

**Fast route (recommended):** run `scripts\build_pbip.py`, open `powerbi\olist-dashboard.pbip`, click
**Refresh**. That creates everything below automatically. If it fails to open or refresh, use the
manual steps in this guide and tell Claude the error text.

**Manual route** (the same model, built by hand):

Do the parts in order. Data folder: `E:\Blackcoffer\powerbi-demo\data\raw`.

## Part 1. Load the data
1. Open Power BI Desktop > **Home > Get data > Text/CSV**. Pick a file > **Transform Data**
   (not Load). Repeat for all 9 files; they all appear in the Power Query window.
2. Rename the queries (right-click > Rename) to the names in the table:

| File | Query name |
|---|---|
| olist_orders_dataset | Orders |
| olist_order_items_dataset | OrderItems |
| olist_order_payments_dataset | Payments |
| olist_order_reviews_dataset | Reviews |
| olist_customers_dataset | Customers |
| olist_sellers_dataset | Sellers |
| olist_products_dataset | Products |
| olist_geolocation_dataset | GeoRaw |
| product_category_name_translation | CategoryNames |

## Part 2. Clean (Power Query)
- **Orders:** set the 5 date columns to *Date/Time* (purchase, approved, carrier, delivered
  customer, estimated). Keep nulls: undelivered orders legitimately have no delivery date.
- **OrderItems:** `price` and `freight_value` to *Fixed decimal number*.
- **Reviews:** `review_score` to *Whole number*. Reviews has some duplicate `order_id`s; keep as is
  (the relationship is many reviews to one order).
- **Products:** merge with CategoryNames: **Home > Merge Queries** on `product_category_name`
  (left outer). Expand `product_category_name_english`, rename it `category_en`, then replace
  null with `unknown`.
- **GeoRaw is 1M rows, so reduce it.** Select `geolocation_state`, **Transform > Group By**,
  with `Avg Lat` = average of `geolocation_lat`, `Avg Lng` = average of `geolocation_lng`.
  Rename the result query to **States** (27 rows). Right-click GeoRaw > untick *Enable load*.
- **Date table:** **Home > New Source > Blank Query > Advanced Editor**, paste, name it `Date`:
  ```
  let
      Dates = List.Dates(#date(2016,9,1), Duration.Days(#date(2018,10,31) - #date(2016,9,1)) + 1, #duration(1,0,0,0)),
      T = Table.FromList(Dates, Splitter.SplitByNothing(), {"Date"}, null, ExtraValues.Error),
      Typed = Table.TransformColumnTypes(T, {{"Date", type date}}),
      Year = Table.AddColumn(Typed, "Year", each Date.Year([Date]), Int64.Type),
      MonthNo = Table.AddColumn(Year, "MonthNo", each Date.Month([Date]), Int64.Type),
      Month = Table.AddColumn(MonthNo, "Month", each Date.ToText([Date], "MMM"), type text),
      YearMonth = Table.AddColumn(Month, "YearMonth", each Date.ToText([Date], "yyyy-MM"), type text)
  in
      YearMonth
  ```
- **Orders needs a date-only key:** in Orders add a custom column `PurchaseDate` =
  `DateTime.Date([order_purchase_timestamp])`, type *Date*.
- **MetricSwitch:** Home > Enter Data, one column `Metric` with rows Revenue, Orders, Avg Order Value.
- **Close & Apply.**

## Part 3. Model (Model view)
One-to-many, single direction; the "one" side is first.

| One side | Many side |
|---|---|
| Orders[order_id] | OrderItems[order_id] |
| Orders[order_id] | Payments[order_id] |
| Orders[order_id] | Reviews[order_id] |
| Customers[customer_id] | Orders[customer_id] |
| Products[product_id] | OrderItems[product_id] |
| Sellers[seller_id] | OrderItems[seller_id] |
| Date[Date] | Orders[PurchaseDate] |
| States[geolocation_state] | Customers[customer_state] |

Right-click `Date` > **Mark as date table** > column `Date`. Hide key columns (right-click > Hide in
report view). Leave MetricSwitch unrelated. Sellers also have a state: that is a second route to
States, so do not create it (it would be ambiguous).

## Part 4. Measures
**Home > New measure** for each in `powerbi/measures.dax` (paste one at a time). Add the
`Delay Bucket` calculated column on Orders. Check these against `profile_data.py`:
Total Revenue 13,591,643.70 | Total Orders 99,441 | Total Payments 16,008,872.12 |
Avg Review Score 4.09 | On-time 91.9% | Avg Delivery Days 12.09.
**Stop here and tell Claude the numbers you see.**

## Part 5. Report pages (after the check passes)
Claude will give the visual-by-visual steps for: Executive Overview, Customers & Geography,
Delivery & Satisfaction, Sellers & Products.
