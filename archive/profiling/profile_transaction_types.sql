-- Profile numerical transaction attributes before
-- assigning data types in the staging layer.
--
-- Identify missing values and conversion failures.
-- Do not modify the original source data.

WITH normalised_values AS (

    SELECT
        NULLIF(TRIM(QUANTITY), '') AS quantity,
        NULLIF(TRIM(SALES_VALUE), '') AS sales_value,
        NULLIF(TRIM(RETAIL_DISC), '') AS retail_disc,
        NULLIF(TRIM(COUPON_DISC), '') AS coupon_disc,
        NULLIF(TRIM(COUPON_MATCH_DISC), '') AS coupon_match_disc

    FROM raw.transaction_data

)

SELECT
    COUNT(*) AS total_records,

    -- Quantity validation.
    COUNT(*) FILTER (
        WHERE quantity IS NULL
    ) AS missing_quantity,

    COUNT(*) FILTER (
        WHERE quantity IS NOT NULL
          AND TRY_CAST(quantity AS INTEGER) IS NULL
    ) AS invalid_quantity,

    -- Sales value validation.
    COUNT(*) FILTER (
        WHERE sales_value IS NULL
    ) AS missing_sales_value,

    COUNT(*) FILTER (
        WHERE sales_value IS NOT NULL
          AND TRY_CAST(sales_value AS DECIMAL(18, 4)) IS NULL
    ) AS invalid_sales_value,

    -- Discount validation.
    COUNT(*) FILTER (
        WHERE retail_disc IS NOT NULL
          AND TRY_CAST(retail_disc AS DECIMAL(18, 4)) IS NULL
    ) AS invalid_retail_disc,

    COUNT(*) FILTER (
        WHERE coupon_disc IS NOT NULL
          AND TRY_CAST(coupon_disc AS DECIMAL(18, 4)) IS NULL
    ) AS invalid_coupon_disc,

    COUNT(*) FILTER (
        WHERE coupon_match_disc IS NOT NULL
          AND TRY_CAST(coupon_match_disc AS DECIMAL(18, 4)) IS NULL
    ) AS invalid_coupon_match_disc

FROM normalised_values;