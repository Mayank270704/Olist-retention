# A/B test plan: does a reminder bring first-time buyers back?

The reminder is the main test. A smaller bundle test follows at the end.

The data shows who returns. It cannot show what makes them return. This test closes that gap.

| | |
|---|---|
| **Question** | Does a reminder message raise the share of new customers who order again within 180 days? |
| **Who** | Every customer whose first order has been delivered, and who may be contacted |
| **Split** | Random, 50/50, by `customer_unique_id`, so one person never lands in both groups |
| **Group A** | Nothing changes |
| **Group B** | One message 7 days after delivery and a second at 30 days, showing items that go with the first purchase. No discount |
| **Why then** | Orders come early: half of returners are back within 57 days of their first order |
| **Joins the test** | 7 days after delivery. Anyone who has already ordered again by then is left out |
| **Main measure** | A new order within 180 days of joining the test |
| **Also watch** | Unsubscribes, complaints, review score, order value |

## Size and length

The starting rate is **1.65%**, not the headline 1.99%, because the clock starts 7 days after delivery and the quickest returners have already ordered. With an 80% chance of detecting a real rise at the 5% level, this many customers are needed:

| Rise to detect | Customers per group | Months to enrol (all 6,393 a month) |
|---|---|---|
| 0.25 points | 43,669 | 13.7 |
| **0.5 points** | **11,637** | **3.6** |
| 1 point | 3,254 | 1.0 |

Plan for the 0.5-point test: about 3.6 months to enrol and 180 days to follow the last customer, so **about 10 months in total**. If fewer customers can be contacted, enrolment takes longer.

## What counts as success

Decide before starting, and look at the result once, at the end.

- **Roll out** if B beats A, the 95% interval for the difference is above zero, and the extra profit covers the cost of the messages. At the assumed 20% margin, a 0.5-point rise is worth about R$0.13 per new customer. Both messages together must cost less than that. If B wins but does not cover its cost, do not roll out.
- **Stop** if the interval includes zero. The honest reading is "no rise we could detect", not "no effect".
- **Stop early** only for harm, such as a clear jump in complaints.

## Why not test a coupon?

A 10% coupon is also used by people who would have returned anyway. At an assumed 20% margin it would have to lift the repeat rate by 1.99 points, roughly doubling it, just to break even.

## Second test: a bundle offer

Customers who bought several items came back more often than similar customers who bought one (+0.53 points). That may be because of the bigger basket, or because keener shoppers fill bigger baskets. Only a test can tell.

| | |
|---|---|
| **Question** | Does offering a matching second item raise the value of the first order? |
| **Who** | New shoppers with one item in the cart, split 50/50 at random |
| **Group A** | The normal cart |
| **Group B** | The cart also shows one matching item from the same category. No discount |
| **Main measure** | Item value per shopper, counting shoppers who buy nothing as zero |
| **Also watch** | Share who complete the order, and repeat orders within 180 days |
| **How to compare** | Everyone in B against everyone in A, never only those who took the bundle |
| **Success** | Item value per shopper rises, and the share who complete the order does not fall |

**Why repeat orders are not the main measure.** If one in ten single-item buyers added an item, and the whole 0.53-point gap were caused by it, the repeat rate would rise by only 0.05 points. That is about 3 extra orders a month, far too small for this store to detect.

**Before starting:** the data has no cart or visit records, so the size of this test has to be worked out from the store's own cart data. Run it on different customers from the reminder test, or record both group labels so that the effects can be separated.
