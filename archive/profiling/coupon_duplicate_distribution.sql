-- Analyse the frequency of repeated coupon mappings.

WITH key_frequency AS (

    SELECT
        COUPON_UPC,
        PRODUCT_ID,
        CAMPAIGN,
        COUNT(*) AS occurrence_count

    FROM raw.coupon

    GROUP BY
        COUPON_UPC,
        PRODUCT_ID,
        CAMPAIGN

)

SELECT
    occurrence_count,
    COUNT(*) AS number_of_keys,
    SUM(occurrence_count) AS total_records,
    SUM(occurrence_count - 1) AS excess_records

FROM key_frequency

GROUP BY occurrence_count
ORDER BY occurrence_count;