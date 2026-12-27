-- 01_schema.sql
-- Raw tables: one per CSV, typed, with no cleaning. Anything we change
-- happens later in 02_clean.sql, so the raw layer always matches the source.

DROP SCHEMA IF EXISTS raw CASCADE;
CREATE SCHEMA raw;

CREATE TABLE raw.customers (
    customer_id               text PRIMARY KEY,  -- new id for EVERY order
    customer_unique_id        text NOT NULL,     -- the actual person
    customer_zip_code_prefix  text,
    customer_city             text,
    customer_state            text
);

CREATE TABLE raw.orders (
    order_id                       text PRIMARY KEY,
    customer_id                    text NOT NULL REFERENCES raw.customers,
    order_status                   text NOT NULL,
    order_purchase_timestamp       timestamp NOT NULL,
    order_approved_at              timestamp,
    order_delivered_carrier_date   timestamp,
    order_delivered_customer_date  timestamp,
    order_estimated_delivery_date  timestamp
);

CREATE TABLE raw.products (
    product_id                  text PRIMARY KEY,
    product_category_name       text,
    product_name_lenght         numeric,   -- spelling as in the source file
    product_description_lenght  numeric,
    product_photos_qty          numeric,
    product_weight_g            numeric,
    product_length_cm           numeric,
    product_height_cm           numeric,
    product_width_cm            numeric
);

CREATE TABLE raw.category_translation (
    product_category_name          text PRIMARY KEY,
    product_category_name_english  text
);

CREATE TABLE raw.sellers (
    seller_id               text PRIMARY KEY,
    seller_zip_code_prefix  text,
    seller_city             text,
    seller_state            text
);

CREATE TABLE raw.order_items (
    order_id             text REFERENCES raw.orders,
    order_item_id        int,
    product_id           text REFERENCES raw.products,
    seller_id            text REFERENCES raw.sellers,
    shipping_limit_date  timestamp,
    price                numeric(12,2),
    freight_value        numeric(12,2),
    PRIMARY KEY (order_id, order_item_id)
);

CREATE TABLE raw.order_payments (
    order_id              text REFERENCES raw.orders,
    payment_sequential    int,
    payment_type          text,
    payment_installments  int,
    payment_value         numeric(12,2),
    PRIMARY KEY (order_id, payment_sequential)
);

-- review_id is NOT unique in the source, so it cannot be the key on its own.
CREATE TABLE raw.order_reviews (
    review_id                text,
    order_id                 text REFERENCES raw.orders,
    review_score             int,
    review_comment_title     text,
    review_comment_message   text,
    review_creation_date     timestamp,
    review_answer_timestamp  timestamp,
    PRIMARY KEY (review_id, order_id)
);
