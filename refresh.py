"""Rebuild everything from the CSV files.

    python refresh.py            load, clean, check, analyse, export, rebuild the dashboard
    python refresh.py --download fetch fresh CSV files first

The whole rebuild is one database transaction. If a "stop" check fails, it is
rolled back and yesterday's good tables and exports stay in place.
"""
import json
import os
import re
import sys
import urllib.request
from pathlib import Path

import pandas as pd
import psycopg2

from dashboard.build_dashboard import build as build_dashboard

ROOT = Path(__file__).resolve().parent
RAW, OUT = ROOT / "data" / "raw", ROOT / "data" / "processed"
MIRROR = "https://huggingface.co/datasets/bulutttt/olist-raw-data/resolve/main/"
TABLES = {  # load order respects foreign keys
    "customers": "olist_customers_dataset.csv",
    "orders": "olist_orders_dataset.csv",
    "products": "olist_products_dataset.csv",
    "category_translation": "product_category_name_translation.csv",
    "sellers": "olist_sellers_dataset.csv",
    "order_items": "olist_order_items_dataset.csv",
    "order_payments": "olist_order_payments_dataset.csv",
    "order_reviews": "olist_order_reviews_dataset.csv",
}


def connect():
    env = ROOT / ".env"
    if env.exists():
        for line in env.read_text().splitlines():
            if "=" in line and not line.lstrip().startswith("#"):
                key, value = line.split("=", 1)
                os.environ.setdefault(key.strip(), value.strip())
    defaults = dict(PGHOST="localhost", PGPORT="5432", PGUSER="postgres",
                    PGPASSWORD="postgres", PGDATABASE="olist")
    cfg = {k: os.environ.get(k, v) for k, v in defaults.items()}
    return psycopg2.connect(host=cfg["PGHOST"], port=cfg["PGPORT"], user=cfg["PGUSER"],
                            password=cfg["PGPASSWORD"], dbname=cfg["PGDATABASE"])


def split_named(sql):
    """Split a file into set-up SQL and {name: query} on '-- name:' lines."""
    parts = re.split(r"^-- name: (\w+)\s*$", sql, flags=re.M)
    return parts[0], dict(zip(parts[1::2], parts[2::2]))


def frame(cur, query):
    cur.execute(query)
    df = pd.DataFrame(cur.fetchall(), columns=[c[0] for c in cur.description])
    for col in df.columns:  # Decimal -> float
        if df[col].map(lambda v: type(v).__name__).eq("Decimal").any():
            df[col] = df[col].astype(float)
    return df


def download():
    RAW.mkdir(parents=True, exist_ok=True)
    for name in TABLES.values():
        print("downloading", name)
        part = RAW / (name + ".part")  # only replaces the old file when complete
        urllib.request.urlretrieve(MIRROR + name, part)
        part.replace(RAW / name)


def main():
    if "--download" in sys.argv:
        download()
    missing = [f for f in TABLES.values() if not (RAW / f).exists()]
    if missing:
        sys.exit(f"Missing in data/raw: {missing}. Run: python refresh.py --download")

    conn = connect()
    results = {}
    try:
        with conn, conn.cursor() as cur:
            run = lambda name: cur.execute((ROOT / "sql" / name).read_text(encoding="utf-8"))
            run("01_schema.sql")
            for table, file in TABLES.items():
                with open(RAW / file, encoding="utf-8-sig") as fh:
                    cur.copy_expert(f"COPY raw.{table} FROM STDIN WITH (FORMAT csv, HEADER match)", fh)
            run("02_clean.sql")
            run("03_checks.sql")
            checks = frame(cur, "SELECT check_name, severity, found, allowed, passed, note "
                                "FROM analytics.data_checks ORDER BY id")
            print(checks[["check_name", "severity", "found", "allowed", "passed"]].to_string(index=False))
            failed = checks[(checks.severity == "stop") & ~checks.passed]
            if len(failed):
                raise RuntimeError("Stopped, nothing was changed: " + "; ".join(failed.check_name))
            for file in ["04_retention.sql", "05_why.sql", "06_segments.sql", "07_impact.sql"]:
                setup, queries = split_named((ROOT / "sql" / file).read_text(encoding="utf-8"))
                if re.sub(r"--.*", "", setup).strip():
                    cur.execute(setup)
                for name, query in queries.items():
                    results[name] = frame(cur, query)
            results["data_checks"] = checks
            results["removed_orders"] = frame(cur, "SELECT * FROM analytics.removed_orders ORDER BY 1")
            results["params"] = frame(cur, "SELECT * FROM analytics.params")
            customers = frame(cur, """
                SELECT row_number() OVER (ORDER BY first_date, customer_id) AS customer_key, customer_id,
                       first_date, state, city, category, items, item_value, review_score,
                       delivery_days, days_late, is_late, days_to_return, is_mature, repeat_180
                  FROM analytics.customers ORDER BY 1""")
            orders = frame(cur, """
                SELECT o.customer_id, o.order_date, o.state, o.category, o.item_value,
                       o.review_score, o.is_late,
                       o.order_date > c.first_date AS is_repeat_order
                  FROM analytics.orders o JOIN analytics.customers c USING (customer_id)
                 ORDER BY o.order_date, o.order_id""")
    finally:
        conn.close()

    # Only reached when every "stop" check passed
    OUT.mkdir(parents=True, exist_ok=True)
    key = customers.set_index("customer_id").customer_key
    orders.insert(0, "customer_key", orders.pop("customer_id").map(key))
    customers.drop(columns="customer_id").to_csv(OUT / "customers.csv.part", index=False)
    orders.to_csv(OUT / "orders.csv.part", index=False)
    (OUT / "results.json.part").write_text(json.dumps(
        {k: json.loads(v.to_json(orient="records", date_format="iso")) for k, v in results.items()},
        indent=1), encoding="utf-8")
    for part in OUT.glob("*.part"):  # swap all files in at the end
        part.replace(part.with_suffix(""))
    build_dashboard()
    for name in ["headline", "monthly_trend", "by_delivery", "by_category", "impact_inputs", "scenarios"]:
        print(f"\n{name}\n{results[name].to_string(index=False)}")


if __name__ == "__main__":
    main()
