"""Sanity-check the raw Olist CSVs before modelling in Power BI.

Prints row counts, null counts, key uniqueness and the headline numbers that the
dashboard must reproduce (orders, revenue, average review score, on-time %).
"""
from pathlib import Path

import pandas as pd

RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
FILES = {
    "orders": "olist_orders_dataset.csv",
    "items": "olist_order_items_dataset.csv",
    "payments": "olist_order_payments_dataset.csv",
    "reviews": "olist_order_reviews_dataset.csv",
    "customers": "olist_customers_dataset.csv",
    "sellers": "olist_sellers_dataset.csv",
    "products": "olist_products_dataset.csv",
    "geo": "olist_geolocation_dataset.csv",
    "categories": "product_category_name_translation.csv",
}


def main() -> None:
    d = {k: pd.read_csv(RAW / v) for k, v in FILES.items()}
    print("== Tables ==")
    for k, df in d.items():
        print(f"{k:11} rows={len(df):>9,}  cols={df.shape[1]:>2}  null cells={int(df.isna().sum().sum()):,}")

    print("\n== Key checks ==")
    print("orders.order_id unique:", d["orders"]["order_id"].is_unique)
    print("customers.customer_id unique:", d["customers"]["customer_id"].is_unique)
    print("customer_unique_id count:", d["customers"]["customer_unique_id"].nunique())
    print("items orphan order_ids:", (~d["items"]["order_id"].isin(d["orders"]["order_id"])).sum())
    print("geo rows per zip prefix (max):", d["geo"].groupby("geolocation_zip_code_prefix").size().max())

    o = d["orders"].copy()
    for c in ["order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"]:
        o[c] = pd.to_datetime(o[c])
    deliv = o.dropna(subset=["order_delivered_customer_date"])
    on_time = (deliv["order_delivered_customer_date"] <= deliv["order_estimated_delivery_date"]).mean()

    print("\n== Headline numbers (dashboard must match) ==")
    print(f"orders: {len(o):,}   delivered: {(o.order_status == 'delivered').sum():,}")
    print(f"date range: {o.order_purchase_timestamp.min():%Y-%m-%d} to {o.order_purchase_timestamp.max():%Y-%m-%d}")
    print(f"item revenue (price): {d['items']['price'].sum():,.2f}")
    print(f"freight: {d['items']['freight_value'].sum():,.2f}")
    print(f"payments total: {d['payments']['payment_value'].sum():,.2f}")
    print(f"avg review score: {d['reviews']['review_score'].mean():.3f}")
    print(f"on-time delivery %: {on_time:.1%}")
    print(f"avg delivery days: {(deliv.order_delivered_customer_date - deliv.order_purchase_timestamp).dt.days.mean():.2f}")


if __name__ == "__main__":
    main()
