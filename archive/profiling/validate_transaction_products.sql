-- Validate product references in transaction records.
-- Measure matched and unmatched transaction records.
-- Preserve all original source data.

WITH transaction_products AS (

    SELECT
        NULLIF(TRIM(PRODUCT_ID), '') AS product_id
    FROM raw.transaction_data

),

product_reference AS (

    SELECT DISTINCT
        NULLIF(TRIM(PRODUCT_ID), '') AS product_id
    FROM raw.product

),

relationship_metrics AS (

    SELECT
        COUNT(*) AS total_records,

        COUNT(*) FILTER (
            WHERE t.product_id IS NULL
        ) AS missing_keys,

        COUNT(*) FILTER (
            WHERE p.product_id IS NOT NULL
        ) AS matched_records,

        COUNT(*) FILTER (
            WHERE t.product_id IS NOT NULL
              AND p.product_id IS NULL
        ) AS unmatched_records

    FROM transaction_products AS t

    LEFT JOIN product_reference AS p
        ON t.product_id = p.product_id

)

SELECT
    total_records,
    missing_keys,
    matched_records,
    unmatched_records,

    ROUND(
        100.0 * matched_records
        / NULLIF(total_records, 0),
        4
    ) AS match_rate_pct,

    CASE
        WHEN missing_keys = 0
         AND unmatched_records = 0
            THEN 'PASS'
        ELSE 'FAIL'
    END AS validation_status

FROM relationship_metrics;