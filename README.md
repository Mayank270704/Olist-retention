# What gets a first-time buyer to order again?

**[Open the live dashboard](https://mayank270704.github.io/Olist-retention/dashboard/)**

A retention analysis of about 99,000 real orders from Olist, a Brazilian online store, using SQL, Python and Power BI.

**The problem.** Only 2 in 100 new customers buy again within 180 days. The store needs to know why, and where to spend its retention budget.

**The decision.** Test a simple reminder message in the first weeks. Do not pay for faster delivery, or a blanket coupon, as a way to win repeat orders.

![Dashboard](dashboard/screenshots/dashboard.png)

*Why the dashboard says 2.00% and this page says 1.99%: the dashboard shows full months only (56,337 customers, January 2017 to February 2018). The 1.99% also includes the 945 customers from the first four days of March 2018, who were followed for 180 days too (57,282 in total).*

The same numbers in Power BI, refreshed from this project's data:

![Power BI report](dashboard/screenshots/powerbi.png)

## Top 3 findings

1. **The problem is everywhere, and it is not new.** The 180-day repeat rate is **1.99%** (1,140 of 57,282 customers). It stayed between 1.7% and 2.6% in every month.
2. **Good service alone does not bring people back.** Customers with on-time delivery *and* a 5-star review returned only **2.14%** of the time. Late delivery wrecks reviews (average 4.27 on time, 2.17 late), but its link to repeat orders is small and uncertain: -0.25 points among similar customers (counting orders in the 120 days after delivery), with a 95% interval from -0.64 to +0.14.
3. **The first basket is a likely driver.** Customers who bought several items returned more often than similar customers who bought one (+0.53 points, interval 0.09 to 0.98). First orders of bags and accessories (3.3%), bedding (2.7%) and sports goods (2.7%) also stand out, even after correcting for 22 comparisons.

## Recommendation and impact

Half of the customers who return do so within 57 days, so act early. Monthly value of a reminder, at 6,393 new customers a month:

| | Low | Expected | High |
|---|---|---|---|
| Assumed rise in repeat rate | 0.25 points | 0.5 points | 1 point |
| Extra sales | R$2,034 | R$4,068 | R$8,136 |
| Extra profit at an **assumed** 20% margin | R$407 | R$814 | R$1,627 |
| *Same rise from a 10% coupon* | *-R$1,416* | *-R$1,212* | *-R$806* |

Profit is before message costs. The reminder breaks even at about R$0.13 per customer for both messages in the expected case. Under these assumptions the coupon loses money unless it lifts the repeat rate by 1.99 points, because people who would have returned anyway also use it. The expected gain is only about 0.4% of monthly sales. That is worth a cheap test, not a large budget.

**Why a reminder, when the finding is about baskets?** The basket link can only be used before the first purchase, and larger baskets may simply come from keener shoppers. A reminder reaches every first-time buyer, and nine in ten of them bought one item. The basket finding shapes its content: it suggests items that go with the first purchase.

A **bundle offer is the second test**. If one in ten single-item buyers added an item, and the whole 0.53-point gap were caused by that, the repeat rate would rise by only 0.05 points, or about 3 extra orders a month. So the bundle should be judged on bigger first orders, with repeat orders as a bonus.

The rise is an assumption until it is tested. The [A/B test plan](report/ab_test_plan.md) covers who, how long and what counts as success for both. The [one-page summary](report/manager_summary.md) is written for a manager.

Separately, late deliveries are worth reducing to protect reviews. Among cities with 500 or more deliveries, Rio de Janeiro, Salvador and Fortaleza have the most late orders above the national rate.

## Definitions

| Term | Meaning |
|---|---|
| Customer | `customer_unique_id`. The other ID, `customer_id`, changes with every order and would show zero repeat customers |
| Repeat | A new order on a **later day**, within 180 days of the first |
| Mature customer | First order at least 180 days before the data ends. Only these are counted, so everyone had equal time |
| Late | Delivered after the promised date |
| Item value | Product prices in R$, without shipping |

Counting anyone with two or more orders gives 4.02% for the same customers. That includes several orders on the same day (1.17 points) and returns after day 180.

## How I know the numbers are right

- **16 automatic checks** run on every refresh: duplicates, missing keys, impossible values, and totals against the source. If a critical one fails, nothing is updated.
- **Two sources agree.** Payments and items plus freight differ by 0.018%.
- **A second calculation matches.** `tests/verify_numbers.py` recomputes the headline numbers from the raw files in pandas, without the database.

| Removed | Orders | Why |
|---|---|---|
| Cancelled | 625 | Not a completed purchase |
| Unavailable | 609 | The store could not supply it |
| After 31 August 2018 | 1 | The last months hold almost no orders |
| **Kept** | **98,206** | |

Customers who first bought in 2016 are left out of the repeat rates, because 2016 was a small pilot.

## Run it

You need Python 3.10+ and PostgreSQL 15 or newer.

```
pip install -r requirements.txt
createdb -U postgres olist
copy .env.example .env          (Windows; use cp on Mac or Linux, then set your password)
python refresh.py --download
python tests/verify_numbers.py
```

Then open `dashboard/index.html` in a browser, or `dashboard/powerbi/OlistRetention.pbip` in Power BI Desktop ([steps](dashboard/powerbi/README.md)). `OlistRetention.pbix` in the same folder has the data already loaded. To rerun the statistics, run the notebooks after `refresh.py`.

**Daily refresh on Windows:** put new CSV files in `data/raw`, then schedule `refresh.py` with Task Scheduler:

```
schtasks /create /tn "Olist refresh" /sc daily /st 06:00 /tr "cmd /c cd /d M:\PROJECTS\olist-retention && python refresh.py"
```

This public dataset is a fixed snapshot, so in practice a refresh gives the same numbers. With live data, the main risks are changed columns, half-loaded days and late-arriving reviews. Column names are checked on load, so a renamed or moved column stops the refresh and the old numbers stay. Also, `data_end` only uses complete months.

## What is in the repo

| Folder | Contents |
|---|---|
| `sql/` | Tables, cleaning, checks, cohorts, breakdowns, RFM segments and money impact |
| `notebooks/` | Data checks, then statistics |
| `dashboard/` | Browser dashboard, and a Power BI project with its data model and DAX measures |
| `excel/` | Quick checks with live formulas |
| `report/` | Manager summary and A/B test plan |
| `data/` | Small sample, link to the full data, and [every column explained](data/README.md) |
| `tests/` | Independent recalculation |

## Assumptions and limits

- **Links, not causes.** Late customers were compared with on-time ones from the same state, month and price band, and larger baskets with single items from the same category, state and price band. Even so, hidden differences can remain. Only an experiment can prove a cause.
- **No profit data.** The 20% margin, 10% coupon and expected rises are assumptions. They sit in one place in `sql/07_impact.sql`.
- **Olist sells through other marketplaces.** Shoppers may not know its name, may have returned to the marketplace without showing up here, and may not be contactable.
- **Missing pieces.** There are no website visits, marketing data or customer ages.
- **The end of the data is thin.** Orders tail off in the last ten days of August 2018, which can slightly lower the repeat rate of the newest customers counted.
- **Old data.** 2016 to 2018, in one country.

## With two more weeks

I would check whether 90 days gives the same answer as 180, model the time to a second order, study which second products follow which first ones, and repeat the matching with seller and shipping distance.

---
Data: [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce), CC BY-NC-SA 4.0.
