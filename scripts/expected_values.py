"""Compute, in pandas, the values the Power BI dashboard should show (independent check)."""
from pathlib import Path

import pandas as pd

R = Path(__file__).resolve().parent.parent / "data" / "raw"
rd = lambda f, **k: pd.read_csv(R / f, **k)
o = rd("olist_orders_dataset.csv", parse_dates=["order_purchase_timestamp", "order_delivered_customer_date", "order_estimated_delivery_date"])
it, pay, rev = rd("olist_order_items_dataset.csv"), rd("olist_order_payments_dataset.csv"), rd("olist_order_reviews_dataset.csv")
cu, pr, cat = rd("olist_customers_dataset.csv"), rd("olist_products_dataset.csv"), rd("product_category_name_translation.csv")

print(f"Total Revenue {it.price.sum():,.2f} | Freight {it.freight_value.sum():,.2f} ({it.freight_value.sum()/it.price.sum():.1%})")
print(f"Total Payments {pay.payment_value.sum():,.2f} | Orders {o.order_id.nunique():,} | Items {len(it):,}")
print(f"Avg Order Value {it.price.sum()/o.order_id.nunique():,.2f} | Avg item price {it.price.mean():.2f}")
print(f"Customers {cu.customer_unique_id.nunique():,}")
n = o.merge(cu, on="customer_id").groupby("customer_unique_id").order_id.nunique()
print(f"Repeat Customer % {(n > 1).mean():.2%}")
d = o.dropna(subset=["order_delivered_customer_date"])
print(f"On-time {(d.order_delivered_customer_date <= d.order_estimated_delivery_date).mean():.1%} | "
      f"Avg delivery days {(d.order_delivered_customer_date - d.order_purchase_timestamp).dt.days.mean():.2f} | "
      f"Review {rev.review_score.mean():.3f}")
o["y"] = o.order_purchase_timestamp.dt.year
ry = it.merge(o[["order_id", "y"]], on="order_id").groupby("y").price.sum()
print("Revenue by year:", {int(k): round(v, 2) for k, v in ry.items()}, f"| 2018 vs 2017: {ry[2018]/ry[2017]-1:+.1%}")
p = pr.merge(cat, how="left", on="product_category_name")
p["c"] = p.product_category_name_english.fillna(p.product_category_name).fillna("unknown")
top = it.merge(p[["product_id", "c"]], on="product_id").groupby("c").price.sum().nlargest(5)
print("Top 5 categories:", {k: round(v) for k, v in top.items()})
print("Payment share:", (pay.groupby("payment_type").payment_value.sum() / pay.payment_value.sum()).round(3).to_dict())
st = it.merge(o[["order_id", "customer_id"]], on="order_id").merge(cu[["customer_id", "customer_state"]], on="customer_id")
print("Top 3 states by revenue:", {k: round(v) for k, v in st.groupby("customer_state").price.sum().nlargest(3).items()})
