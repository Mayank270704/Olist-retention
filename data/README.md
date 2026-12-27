# Data

**Source:** [Brazilian E-Commerce Public Dataset by Olist](https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce) on Kaggle, licensed [CC BY-NC-SA 4.0](https://creativecommons.org/licenses/by-nc-sa/4.0/). Real, anonymised orders from 2016 to 2018. Changes made: cleaned and combined as described in `sql/02_clean.sql`. The data files here keep the same licence.

- `raw/`: the full CSV files. Not in Git. Download them from Kaggle into this folder, or run `python refresh.py --download`, which uses a public copy.
- `sample/`: every linked row for 200 customers, 20 of them repeat buyers. For looking at the structure only. The rates in it mean nothing.
- `processed/`: made by `refresh.py` and the statistics notebook. Used by the dashboards.

## How the tables connect

`customers` 1 to 1 `orders` (each order gets its own `customer_id`), `orders` 1 to many `order_items`, `order_payments` and `order_reviews`, `order_items` many to 1 `products` and `sellers`.

## Raw columns used

| Table | Column | Meaning |
|---|---|---|
| customers | `customer_id` | New for **every order**. Never use it to count repeat customers |
| customers | `customer_unique_id` | The person. Used for all repeat rates |
| customers | `customer_city`, `customer_state` | Delivery location |
| orders | `order_id` | One order |
| orders | `order_status` | delivered, shipped, canceled, unavailable and others |
| orders | `order_purchase_timestamp` | When the order was placed |
| orders | `order_delivered_customer_date` | When it arrived. Empty if it had not |
| orders | `order_estimated_delivery_date` | The date promised to the customer |
| order_items | `order_item_id` | Item number inside the order |
| order_items | `price`, `freight_value` | Item price and shipping, in Brazilian reais (R$) |
| order_payments | `payment_sequential`, `payment_value` | One order can have several payments |
| order_reviews | `review_id` | **Not unique** in the source |
| order_reviews | `review_score` | 1 to 5 |
| order_reviews | `review_answer_timestamp` | Used to keep the latest review |
| products | `product_category_name` | Portuguese, translated with the small category file |

`raw/` also needs the category file. The geolocation file is not used.

## Processed: `customers.csv` (one row per customer, from their first order)

| Column | Meaning |
|---|---|
| `customer_key` | Number that replaces the long ID |
| `first_date`, `state`, `city`, `category` | Date, place and main category of the first order |
| `items`, `item_value` | Items and their value in R$, without shipping |
| `review_score` | Review of the first order |
| `delivery_days`, `days_late` | Days to arrive, and days after the promised date (negative means early) |
| `is_late` | Delivered after the promised date. Empty if there is no delivery date |
| `days_to_return` | Days until the next order on a later day. Empty if none |
| `is_mature` | Could be followed for the full 180 days |
| `repeat_180` | Came back within 180 days. Only use it where `is_mature` is true |

`orders.csv` has one row per valid order, with `customer_key`, `order_date`, `state`, `category`, `item_value`, `review_score`, `is_late` and `is_repeat_order`. `results.json` holds every SQL result, and `statistics.json` the test results.
