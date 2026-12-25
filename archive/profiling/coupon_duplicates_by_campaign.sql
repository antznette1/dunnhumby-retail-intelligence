-- Investigate whether duplicate coupon mappings
-- are concentrated in particular campaigns.

WITH campaign_metrics AS (

    SELECT
        CAMPAIGN,
        COUNT(*) AS total_records,

        COUNT(DISTINCT (
            COUPON_UPC,
            PRODUCT_ID
        )) AS distinct_mappings

    FROM raw.coupon

    GROUP BY CAMPAIGN

)

SELECT
    CAMPAIGN,
    total_records,
    distinct_mappings,

    total_records - distinct_mappings
        AS excess_records,

    ROUND(
        100.0 * (total_records - distinct_mappings)
        / NULLIF(total_records, 0),
        2
    ) AS duplicate_rate_pct

FROM campaign_metrics

ORDER BY
    duplicate_rate_pct DESC,
    CAMPAIGN;