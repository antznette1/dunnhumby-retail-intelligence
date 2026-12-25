-- Establish historical transaction control totals.
-- These totals will be used to reconcile raw,
-- staging and downstream fact tables.
-- Apply the agreed monetary precision before aggregation.

WITH typed_transactions AS (

    SELECT
        TRIM(BASKET_ID) AS basket_id,
        TRIM(household_key) AS household_key,
        TRIM(PRODUCT_ID) AS product_id,
        TRIM(STORE_ID) AS store_id,

        CAST(QUANTITY AS INTEGER) AS quantity,

        CAST(SALES_VALUE AS DECIMAL(18, 2))
            AS sales_value,

        CAST(RETAIL_DISC AS DECIMAL(18, 2))
            AS retail_disc,

        CAST(COUPON_DISC AS DECIMAL(18, 2))
            AS coupon_disc,

        CAST(COUPON_MATCH_DISC AS DECIMAL(18, 2))
            AS coupon_match_disc

    FROM raw.transaction_data

)

SELECT
    COUNT(*) AS total_records,

    COUNT(DISTINCT basket_id) AS total_baskets,

    COUNT(DISTINCT household_key) AS total_households,

    COUNT(DISTINCT product_id) AS distinct_products,

    COUNT(DISTINCT store_id) AS distinct_stores,

    SUM(quantity) AS total_quantity,

    SUM(sales_value) AS total_sales_value,

    SUM(retail_disc) AS total_retail_discount,

    SUM(coupon_disc) AS total_coupon_discount,

    SUM(coupon_match_disc) AS total_coupon_match_discount,

    SUM(sales_value + coupon_disc)
        AS total_customer_expenditure

FROM typed_transactions;