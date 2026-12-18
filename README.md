# Olist e-commerce dashboard in Power BI

A four-page Power BI dashboard on the public **Olist Brazilian E-commerce** dataset from Kaggle
(9 related tables, 99,441 orders, Sep 2016 to Oct 2018). The data is modelled as a star schema,
with Power Query cleaning and 22 DAX measures.

Dataset: <https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce> (real, anonymised data).

![Executive Overview](docs/screenshots/1-executive-overview.png)

## 1. Data model

```
Customers --< Orders >-- (Date)          Orders --< OrderItems >-- Products
   |             |                                      |
 States     Payments, Reviews                        Sellers
```

| Table | Rows | Role |
|---|---|---|
| Orders | 99,441 | order header, 5 timestamps, `Delay Bucket` column |
| OrderItems | 112,650 | fact: `price`, `freight_value` |
| Payments | 103,886 | fact: `payment_value`, `payment_type` |
| Reviews | 99,224 | fact: `review_score` |
| Customers, Sellers, Products | 99,441 / 3,095 / 32,951 | dimensions (Products gets English category names) |
| States | 27 | average latitude and longitude per state, reduced from 1,000,163 geolocation rows |
| Date | 791 | generated calendar, marked as the date table |
| MetricSwitch | 3 | helper table for the `Selected Metric` measure |

All relationships are one-to-many with single-direction filters (see `scripts/build_pbip.py`).

## 2. Open it

You need Power BI Desktop (Windows, free), Python 3.10+ and a Kaggle login.

```powershell
python -m venv .venv
.venv\Scripts\python -m pip install -r requirements.txt
.venv\Scripts\kaggle auth login                       # once
.venv\Scripts\python scripts\download_data.py         # CSVs into data\raw
.venv\Scripts\python scripts\profile_data.py          # row counts and headline numbers
.venv\Scripts\python scripts\build_pbip.py            # writes powerbi\olist-dashboard.pbip
```

Then double-click `powerbi\olist-dashboard.pbip`, and in Power BI Desktop click
**Home > Refresh**. If the data folder moved, change the `DataFolder` parameter under
**Transform data > Edit parameters**. Save as `.pbix` if you want a single file.

## 3. Pages

| Page | Shows |
|---|---|
| Executive Overview | revenue, orders, average order value, review score, YoY; revenue by month; top 10 categories; revenue by state |
| Customers & Geography | customers, repeat rate, payments; orders by state and city; payment method share |
| Delivery & Satisfaction | on-time %, delivery days, review score; orders by delay bucket; delivery days vs review score by state |
| Sellers & Products | items sold, freight %; revenue treemap; top sellers table; price vs volume by category |

![Customers and geography](docs/screenshots/2-customers-geography.png)
![Delivery and satisfaction](docs/screenshots/3-delivery-satisfaction.png)
![Sellers and products](docs/screenshots/4-sellers-products.png)

## 4. Numbers the dashboard should show

Calculated independently in pandas (`scripts/expected_values.py`, output in `docs/expected-values.txt`):

| Measure | Value |
|---|---|
| Total Revenue (item prices) | 13,591,643.70 |
| Total Payments | 16,008,872.12 |
| Orders | 99,441 |
| Avg Order Value | 136.68 (revenue / all orders, including 775 with no items) |
| On-time Delivery % | 91.9% |
| Avg Delivery Days | 12.09 |
| Avg Review Score | 4.09 |
| Revenue 2018 vs 2017 | +20.0% (2018 has real data for Jan to Aug only; Sep and Oct hold 20 orders) |
| Top categories | health_beauty, watches_gifts, bed_bath_table |
| Top states by revenue | SP, RJ, MG |

## 5. DAX measures

All measures are in `powerbi/measures.dax`. Highlights: time intelligence (`Revenue YoY %`,
`Revenue MoM %`, `Revenue YTD`, `Running Total Revenue`), `On-time Delivery %` with variables,
`Repeat Customer %` with `ADDCOLUMNS`, `Category Rank` with `RANKX`, and a metric switch with `SWITCH`.

## 6. Limits

- Revenue means item prices. Payments total is higher (it also includes freight).
- Sep and Oct 2018 hold only 20 orders. The month charts use the `... (Monthly)` measures, which leave those two months blank so the lines do not fall to zero; totals include them.
- `Revenue YoY %` shows a value only when one year is in focus (a year slicer, or a month on the chart axis).
- Slicers are per page, not synced between pages.
- Customer-level and geographic views use the 96,096 unique customers, not the 99,441 customer ids.
