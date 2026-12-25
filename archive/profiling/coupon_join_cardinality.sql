-- Measure the impact of joining coupon redemptions
-- to coupon-product mappings.
--
-- Compare raw mappings with distinct mappings to
-- separate exact duplication from legitimate fan-out.

WITH coupon_cardinality AS (

    SELECT
        TRIM(COUPON_UPC) AS coupon_upc,
        TRIM(CAMPAIGN) AS campaign,

        COUNT(*) AS raw_matches,

        COUNT(DISTINCT TRIM(PRODUCT_ID))
            AS distinct_product_matches

    FROM raw.coupon

    GROUP BY
        TRIM(COUPON_UPC),
        TRIM(CAMPAIGN)

),

redemption_matches AS (

    SELECT
        COALESCE(c.raw_matches, 0)
            AS raw_matches,

        COALESCE(c.distinct_product_matches, 0)
            AS distinct_product_matches

    FROM raw.coupon_redempt AS r

    LEFT JOIN coupon_cardinality AS c
        ON TRIM(r.COUPON_UPC) = c.coupon_upc
        AND TRIM(r.CAMPAIGN) = c.campaign

)

SELECT
    COUNT(*) AS original_redemptions,

    COUNT(*) FILTER (
        WHERE raw_matches = 0
    ) AS unmatched_redemptions,

    COUNT(*) FILTER (
        WHERE raw_matches > 1
    ) AS redemptions_with_multiple_matches,

    SUM(raw_matches)
        AS raw_inner_join_rows,

    SUM(distinct_product_matches)
        AS deduplicated_inner_join_rows,

    SUM(raw_matches - distinct_product_matches)
        AS rows_from_exact_duplication,

    MAX(distinct_product_matches)
        AS max_products_per_redeemed_coupon,

    ROUND(
        SUM(raw_matches) / NULLIF(COUNT(*), 0),
        2
    ) AS raw_fanout_factor,

    ROUND(
        SUM(distinct_product_matches)
        / NULLIF(COUNT(*), 0),
        2
    ) AS deduplicated_fanout_factor

FROM redemption_matches;