-- Compare exact source duplicates with duplicates
-- identified after key normalisation.

WITH duplicate_metrics AS (

    SELECT
        COUNT(*) AS total_records,

        COUNT(DISTINCT (
            COUPON_UPC,
            PRODUCT_ID,
            CAMPAIGN
        )) AS distinct_raw_records,

        COUNT(DISTINCT (
            NULLIF(TRIM(COUPON_UPC), ''),
            NULLIF(TRIM(PRODUCT_ID), ''),
            NULLIF(TRIM(CAMPAIGN), '')
        )) AS distinct_normalised_records

    FROM raw.coupon

)

SELECT
    total_records,
    distinct_raw_records,
    distinct_normalised_records,

    total_records - distinct_raw_records
        AS exact_duplicate_records,

    distinct_raw_records - distinct_normalised_records
        AS additional_normalisation_duplicates

FROM duplicate_metrics;