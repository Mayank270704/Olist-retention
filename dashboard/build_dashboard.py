"""Fill dashboard/template.html with the latest data -> dashboard/index.html"""
import json
from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parents[1]


def build():
    c = pd.read_csv(ROOT / "data/processed/customers.csv")
    results = json.loads((ROOT / "data/processed/results.json").read_text(encoding="utf-8"))
    months = [r["cohort_month"][:7] for r in results["monthly_trend"]]  # complete months only
    c["month"] = c.first_date.str[:7]
    c = c[c.month.isin(months)]
    states, categories = sorted(c.state.unique()), sorted(c.category.unique())
    # 0 on time, 1 = 1-3 days late, 2 = 4-7, 3 = 8+, 4 = no delivery date
    group = pd.cut(c.days_late, [-9999, 0, 3, 7, 9999], labels=False).fillna(4).astype(int)
    cube = pd.DataFrame({
        "m": c.month.map(months.index), "s": c.state.map(states.index),
        "c": c.category.map(categories.index), "d": group, "n": 1,
        "back": c.repeat_180.astype(int), "late": group.between(1, 3).astype(int),
        "reviews": c.review_score.notna().astype(int), "score": c.review_score.fillna(0).astype(int),
        "one": c.review_score.eq(1).astype(int),
    }).groupby(["m", "s", "c", "d"], as_index=False).sum()
    data = dict(months=months, states=states, categories=categories,
                data_end=results["params"][0]["data_end"][:10], rows=cube.values.tolist())
    html = (ROOT / "dashboard/template.html").read_text(encoding="utf-8")
    html = html.replace("/*DATA*/", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c"))
    (ROOT / "dashboard/index.html").write_text(html, encoding="utf-8")


if __name__ == "__main__":
    build()
