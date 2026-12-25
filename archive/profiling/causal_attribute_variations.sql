-- Investigate which promotional attributes vary
-- within repeated product-store-week combinations.

WITH key_groups AS (

    SELECT
        TRIM(PRODUCT_ID) AS product_id,
        TRIM(STORE_ID) AS store_id,
        TRIM(WEEK_NO) AS week_no,

        COUNT(DISTINCT (display IS NULL, display))
            AS display_variants,

        COUNT(DISTINCT (mailer IS NULL, mailer))
            AS mailer_variants

    FROM raw.causal_data

    GROUP BY
        TRIM(PRODUCT_ID),
        TRIM(STORE_ID),
        TRIM(WEEK_NO)

    HAVING COUNT(*) > 1

),

classified_groups AS (

    SELECT
        CASE
            WHEN display_variants > 1
             AND mailer_variants > 1
                THEN 'Both attributes differ'

            WHEN display_variants > 1
                THEN 'Display differs'

            WHEN mailer_variants > 1
                THEN 'Mailer differs'

            ELSE 'Identical attributes'

        END AS variation_type

    FROM key_groups

)

SELECT
    variation_type,
    COUNT(*) AS number_of_keys,

    ROUND(
        100.0 * COUNT(*) / SUM(COUNT(*)) OVER (),
        2
    ) AS percentage

FROM classified_groups

GROUP BY variation_type
ORDER BY number_of_keys DESC;