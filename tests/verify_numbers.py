"""Second, independent calculation of the headline numbers.

The main analysis is written in SQL. This script starts again from the raw CSV
files, uses only pandas, and compares the answers with
data/processed/results.json. It shares no code with the SQL on purpose: if both
routes agree, a join or date mistake in either one is unlikely.

Run:   python tests/verify_numbers.py
Exit:  0 if every number matches, 1 if anything differs.
"""
import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
RESULTS = ROOT / "data" / "processed" / "results.json"

COHORT_START = pd.Timestamp("2017-01-01")
DATA_END = pd.Timestamp("2018-08-31")
WINDOW_DAYS = 180
MIN_GROUP = 400  # smallest state or category that is reported
MIN_CITY = 500   # smallest city (delivered orders) in the late-delivery ranking


def read(name, **kwargs):
    return pd.read_csv(RAW / f"olist_{name}_dataset.csv", **kwargs)


def pct(flags):
    """Share of True values, as a percentage."""
    return 100 * flags.mean()


# --------------------------------------------------------------- 1. Load
orders = read("orders", parse_dates=[
    "order_purchase_timestamp", "order_delivered_customer_date",
    "order_estimated_delivery_date"])
people = read("customers")
items = read("order_items")
reviews = read("order_reviews", parse_dates=["review_answer_timestamp"])
products = read("products")
names = pd.read_csv(RAW / "product_category_name_translation.csv",
                    encoding="utf-8-sig")

# --------------------------------------------- 2. One row per valid order
orders["day"] = orders["order_purchase_timestamp"].dt.normalize()
valid = orders[~orders["order_status"].isin(["canceled", "unavailable"])
               & (orders["day"] <= DATA_END)]
valid = valid.merge(people, on="customer_id", how="left", validate="1:1")

# Item value per order (freight not included). Orders without items stay in.
valid["value"] = valid["order_id"].map(items.groupby("order_id")["price"].sum())

# Late compares calendar days, and is blank when there is no delivery date.
delivered = valid["order_delivered_customer_date"].dt.normalize()
promised = valid["order_estimated_delivery_date"].dt.normalize()
valid["late"] = (delivered > promised).astype(float).where(delivered.notna())

# Some orders have several reviews: keep the latest answer.
latest = (reviews.sort_values(["review_answer_timestamp", "review_id"])
          .drop_duplicates("order_id", keep="last").set_index("order_id"))
valid["score"] = valid["order_id"].map(latest["review_score"])

# Main category = the one with the most money in the order; ties go A to Z.
products = products.merge(names, on="product_category_name", how="left")
products["category"] = (products["product_category_name_english"]
                        .fillna(products["product_category_name"])
                        .fillna("unknown"))
lines = items.merge(products[["product_id", "category"]],
                    on="product_id", how="left", validate="m:1")
lines["category"] = lines["category"].fillna("unknown")
spend = lines.groupby(["order_id", "category"], as_index=False)["price"].sum()
spend["price"] = spend["price"].round(2)  # so that equal sums really tie
main = (spend.sort_values(["order_id", "price", "category"],
                          ascending=[True, False, True])
        .drop_duplicates("order_id").set_index("order_id")["category"])
valid["category"] = valid["order_id"].map(main).fillna("unknown")

# ------------------------------------------------- 3. One row per customer
valid = valid.sort_values(["order_purchase_timestamp", "order_id"])
first = valid.drop_duplicates("customer_unique_id").set_index("customer_unique_id")
first = first[first["day"] >= COHORT_START].copy()
first["orders_ever"] = valid["customer_unique_id"].value_counts()

# Second shopping day = earliest order day after the first order day.
history = valid.join(first["day"].rename("first_day"),
                     on="customer_unique_id", how="inner")
second_day = (history[history["day"] > history["first_day"]]
              .groupby("customer_unique_id")["day"].min())
first["gap"] = (second_day - first["day"]).dt.days  # blank if never returned

# Judge only customers whose full 180-day window is inside the data.
mature = first[first["day"] + pd.Timedelta(days=WINDOW_DAYS) <= DATA_END].copy()
mature["back"] = mature["gap"].between(1, WINDOW_DAYS)
returned = mature[mature["back"]]

# Everything a returner bought on the second shopping day.
visits = history.join(second_day.rename("second_day"),
                      on="customer_unique_id", how="inner")
visits = visits[(visits["day"] == visits["second_day"])
                & visits["customer_unique_id"].isin(returned.index)]
second_value = visits.groupby("customer_unique_id")["value"].sum(min_count=1)

# ------------------------------------------------- 4. Compare with the SQL
published = json.loads(RESULTS.read_text(encoding="utf-8"))
rows = []


def check(name, mine, theirs, decimals):
    """Match if the published value is a correct rounding of ours."""
    ok = (mine is not None and theirs is not None
          and abs(mine - theirs) <= 0.5 * 10 ** -decimals + 1e-6)
    rows.append((name, mine, theirs, ok))


def check_text(name, mine, theirs):
    rows.append((name, mine, theirs, mine == theirs))


def check_groups(label, table, key, mine, columns):
    """Compare a grouped table, including which groups are in it."""
    theirs = {row[key]: row for row in published[table]}
    for group in sorted(set(mine.index) | set(theirs)):
        for column, decimals in columns.items():
            a = float(mine.at[group, column]) if group in mine.index else None
            b = theirs[group][column] if group in theirs else None
            check(f"{label} {group}: {column}", a, b, decimals)


def summarise(by):
    return mature.groupby(by).agg(
        customers=("back", "size"), came_back=("back", "sum"),
        repeat_pct=("back", pct), late_pct=("late", pct))


head = published["headline"][0]
check("Mature customers", len(mature), head["mature_customers"], 0)
check("Returned within 180 days", len(returned), head["came_back"], 0)
check("Repeat %", pct(mature["back"]), head["repeat_180_pct"], 2)
check("Naive % with 2+ orders", pct(mature["orders_ever"] >= 2),
      head["naive_2plus_orders_pct"], 2)

days = published["days_to_return"][0]
check("Mean days to return", returned["gap"].mean(), days["mean_days"], 1)
check("Median days to return", returned["gap"].median(), days["median_days"], 1)

# The published late group is split into three bands, so add them back up.
# Its overall rate is implied by the on-time rate minus the published gap.
impact = published["impact_inputs"][0]
on_time, late = mature[mature["late"] == 0], mature[mature["late"] == 1]
bands = published["by_delivery"]
check("On-time first orders", len(on_time), bands[0]["customers"], 0)
check("On-time repeat %", pct(on_time["back"]), bands[0]["repeat_pct"], 2)
check("Late first orders", len(late), sum(b["customers"] for b in bands[1:]), 0)
check("Late first orders (impact table)", len(late), impact["late_customers"], 0)
check("On-time minus late, points", pct(on_time["back"]) - pct(late["back"]),
      impact["late_gap_points"], 3)

happy = on_time[on_time["score"] == 5]
check("On time + 5 stars: customers", len(happy),
      published["happy_path"][0]["customers"], 0)
check("On time + 5 stars: repeat %", pct(happy["back"]),
      published["happy_path"][0]["repeat_pct"], 2)

kept = next(r for r in published["removed_orders"] if "Kept" in r["outcome"])
check("Valid orders", len(valid), kept["orders"], 0)
check("Item value, valid orders (R$)", valid["value"].sum(), kept["item_value"], 2)
check("Second visit, mean item value (R$)", second_value.mean(),
      impact["repeat_order_mean"], 2)
recent = first["day"].between("2018-03-01", "2018-08-31").sum() / 6
check("New customers a month, Mar-Aug 2018", recent,
      impact["new_customers_per_month"], 0)

states = summarise("customer_state")
check_groups("State", "by_state", "state", states[states["customers"] >= MIN_GROUP],
             {"customers": 0, "repeat_pct": 2, "late_pct": 1})
categories = summarise("category")
check_groups("Category", "by_category", "category",
             categories[categories["customers"] >= MIN_GROUP],
             {"customers": 0, "came_back": 0, "repeat_pct": 2})

months = summarise(mature["day"].dt.strftime("%Y-%m-01T00:00:00.000"))
months = months.rename(columns={"customers": "new_customers"})
# Only full months: every customer of the month must have had the 180 days.
month_size = first["day"].dt.strftime("%Y-%m-01T00:00:00.000").value_counts()
months = months[months["new_customers"] == month_size.reindex(months.index)]
check_groups("Cohort", "monthly_trend", "cohort_month", months,
             {"new_customers": 0, "repeat_pct": 2})

# Late cities: ranked by late orders beyond what the city would have had at the
# late rate of the rest of the country. Only cities with enough deliveries.
shipped = valid[valid["late"].notna()]
cities = shipped.groupby(["customer_city", "customer_state"])["late"].agg(["size", "sum"])
rest_rate = ((cities["sum"].sum() - cities["sum"])
             / (cities["size"].sum() - cities["size"]))
cities["excess"] = cities["sum"] - cities["size"] * rest_rate
top = cities[cities["size"] >= MIN_CITY].sort_values("excess", ascending=False).head(5).reset_index()
for i, theirs in enumerate(published["late_cities"]):
    mine = top.loc[i]
    check_text(f"Late city {i + 1}", mine["customer_city"], theirs["city"].lower())
    check(f"Late city {i + 1}: delivered", mine["size"], theirs["delivered"], 0)
    check(f"Late city {i + 1}: late", mine["sum"], theirs["late"], 0)
    check(f"Late city {i + 1}: excess late", mine["excess"], theirs["excess_late"], 0)

# --------------------------------------------------------------- 5. Report


def show(value):
    if value is None:
        return "missing"
    return value if isinstance(value, str) else f"{value:,.3f}"


print(f"{'Check':<58}{'pandas':>18}{'results.json':>18}  Result")
for name, mine, theirs, ok in rows:
    print(f"{name:<58}{show(mine):>18}{show(theirs):>18}  "
          f"{'match' if ok else 'MISMATCH'}")
bad = sum(not row[3] for row in rows)
print(f"\n{len(rows) - bad} of {len(rows)} numbers match, {bad} mismatch")
sys.exit(1 if bad else 0)
