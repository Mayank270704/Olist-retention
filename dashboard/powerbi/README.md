# Power BI dashboard

![Power BI report](../screenshots/powerbi.png)

`OlistRetention.pbix` opens with the data already loaded. `OlistRetention.pbip` is the same report saved as text files, so changes can be read in Git. It holds no data until you press Refresh.

The report was refreshed in Power BI Desktop on 28 December 2026, and every measure below matched its expected value.

## Open the project version

1. Run `python refresh.py` so `data/processed/customers.csv` and `orders.csv` exist.
2. Open `OlistRetention.pbip` in a recent Power BI Desktop. If an older version refuses, turn on the Power BI Project and PBIR options under File > Options > Preview features, then restart.
3. If the project is not in `M:\PROJECTS\olist-retention`, go to Home > Transform data > Edit parameters and set `DataFolder` to your `data\processed\` folder. **Keep the backslash at the end.**
4. Press Refresh. If Desktop asks about privacy levels, choose Organizational for the drive.
5. Compare the totals with the table below, with no slicer selected.
6. To update the `.pbix`, use File > Save as and choose the `.pbix` type.
7. Home > Publish puts it on the Power BI service (work or school account needed). A scheduled refresh there needs a gateway, because the CSV files are on your PC.

## Model

One row per customer (`Customers`), one row per order (`Orders`) and one row per day (`Date`, marked as the date table).

| From | To | Active |
|---|---|---|
| Orders[customer_key] | Customers[customer_key] | yes |
| Orders[order_date] | Date[Date] | yes |
| Customers[first_date] | Date[Date] | no |

**Why the last one is inactive.** If it were active, a month could reach `Orders` in two ways: directly, or through `Customers`. Power BI does not allow two active paths. So the customer measures switch it on with `USERELATIONSHIP`.

What this means for the slicers:

- **Month** means month of *first order* for customer numbers, and month of *order* for item value.
- **State** and **First category** always describe the customer's first order.

Undelivered orders are labelled "No delivery date". In DAX a blank equals `FALSE`, so a plain true/false late column would have counted them as on time.

## Measures and the values to expect

| Measure | DAX | Expected total | Source |
|---|---|---|---|
| New Customers | `CALCULATE(COUNTROWS(Customers), USERELATIONSHIP(Customers[first_date], 'Date'[Date]))` | 94,697 | rows in `customers.csv` |
| Mature Customers | `CALCULATE([New Customers], Customers[is_mature] = TRUE())` | 57,282 | `headline` |
| Returned in 180 Days | `CALCULATE([Mature Customers], Customers[repeat_180] = TRUE())` | 1,140 | `headline` |
| Repeat Rate 180d | `DIVIDE([Returned in 180 Days], [Mature Customers])` | 1.99% | `headline` |
| Repeat Rate Complete Months | `VAR LastDay = MAX('Date'[Date]) VAR DataEnd = CALCULATE(MAX('Date'[Date]), REMOVEFILTERS('Date')) RETURN IF(LastDay + 180 <= DataEnd, [Repeat Rate 180d])` | blank in total; Jan 2017 1.73%, Sep 2017 2.60%, Feb 2018 1.97%, blank from Mar 2018 | `monthly_trend` |
| Late First Orders % | `DIVIDE(CALCULATE([Mature Customers], Customers[delivery_status] = "Late"), CALCULATE([Mature Customers], Customers[delivery_status] IN {"On time", "Late"}))` | 6.99% | `impact_inputs.late_share_pct` |
| Avg Review | `CALCULATE(AVERAGE(Customers[review_score]), Customers[is_mature] = TRUE(), USERELATIONSHIP(Customers[first_date], 'Date'[Date]))` | 4.08 (4.27 for "On time or early") | `customers.csv`; 4.27 from `by_delivery` |
| Repeat Rate On Time | `CALCULATE([Repeat Rate 180d], Customers[delivery_status] = "On time")` | 2.03% | `by_delivery` |
| Repeat Rate Late | `CALCULATE([Repeat Rate 180d], Customers[delivery_status] = "Late")` | 1.58% | `customers.csv`; the gap to on time is 0.448 points, as in `impact_inputs` |
| Item Value | `SUM(Orders[item_value])` | R$ 13,448,071 | `orders.csv`, see note |
| Returning Share of Item Value | `DIVIDE(CALCULATE([Item Value], Orders[is_repeat_order] = TRUE()), [Item Value])` | 2.16% | `orders.csv`, see note |

Sources are sections of `data/processed/results.json` unless a CSV is named. "Mature" means the first order was at least 180 days before the data ends.

**Note on item value.** `orders.csv` leaves out customers who first bought in 2016 (the pilot). The SQL query `revenue_mix` includes their later orders. So monthly item value can be a little lower here, and the returning share can differ by up to 0.07 points (July 2017).

Check the charts too: repeat rate by delivery should read 2.03%, 1.83%, 1.37%, 1.56% (on time, 1-3, 4-7, 8+ days late), and `bed bath table` should show 5,536 customers and 2.75%.
