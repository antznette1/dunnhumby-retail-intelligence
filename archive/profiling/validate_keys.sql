-- Validate PRODUCT_ID as a candidate primary key.
-- Treat empty and whitespace-only identifiers as missing.
-- Do not modify the original source data.

WITH normalised_keys AS (

    SELECT
        NULLIF(TRIM(PRODUCT_ID), '') AS product_id
    FROM raw.product

),

key_metrics AS (

    SELECT
        COUNT(*) AS total_records,
        COUNT(product_id) AS non_null_keys,
        COUNT(DISTINCT product_id) AS distinct_keys
    FROM normalised_keys

)

SELECT
    total_records,
    distinct_keys,
    total_records - non_null_keys AS missing_keys,
    non_null_keys - distinct_keys AS duplicate_records,

    CASE
        WHEN total_records = distinct_keys THEN 'PASS'
        ELSE 'FAIL'
    END AS validation_status

FROM key_metrics;