-- Validate the intended grain of every staging table.
--
-- Each table must have:
-- 1. No missing key components.
-- 2. No duplicate key combinations.
--
-- Coupon mappings should now pass after deduplication.
-- Promotion configurations retain their expanded grain.

WITH key_checks AS (

    SELECT
        'stg_product' AS table_name,
        COUNT(*) AS total_records,
        COUNT(*) FILTER (
            WHERE product_id IS NULL
        ) AS missing_keys,
        COUNT(DISTINCT product_id) AS distinct_keys
    FROM staging.stg_product

    UNION ALL

    SELECT
        'stg_hh_demographic',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE household_key IS NULL
        ),
        COUNT(DISTINCT household_key)
    FROM staging.stg_hh_demographic

    UNION ALL

    SELECT
        'stg_campaign_desc',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE campaign_id IS NULL
        ),
        COUNT(DISTINCT campaign_id)
    FROM staging.stg_campaign_desc

    UNION ALL

    SELECT
        'stg_campaign_table',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE household_key IS NULL
               OR campaign_id IS NULL
        ),
        COUNT(DISTINCT (household_key, campaign_id))
            FILTER (
                WHERE household_key IS NOT NULL
                  AND campaign_id IS NOT NULL
            )
    FROM staging.stg_campaign_table

    UNION ALL

    SELECT
        'stg_coupon',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE coupon_upc IS NULL
               OR product_id IS NULL
               OR campaign_id IS NULL
        ),
        COUNT(DISTINCT (
            coupon_upc,
            product_id,
            campaign_id
        )) FILTER (
            WHERE coupon_upc IS NOT NULL
              AND product_id IS NOT NULL
              AND campaign_id IS NOT NULL
        )
    FROM staging.stg_coupon

    UNION ALL

    SELECT
        'stg_coupon_redempt',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE household_key IS NULL
               OR redemption_day IS NULL
               OR coupon_upc IS NULL
               OR campaign_id IS NULL
        ),
        COUNT(DISTINCT (
            household_key,
            redemption_day,
            coupon_upc,
            campaign_id
        )) FILTER (
            WHERE household_key IS NOT NULL
              AND redemption_day IS NOT NULL
              AND coupon_upc IS NOT NULL
              AND campaign_id IS NOT NULL
        )
    FROM staging.stg_coupon_redempt

    UNION ALL

    SELECT
        'stg_causal_data',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE product_id IS NULL
               OR store_id IS NULL
               OR study_week IS NULL
               OR display_code IS NULL
               OR mailer_code IS NULL
        ),
        COUNT(DISTINCT (
            product_id,
            store_id,
            study_week,
            display_code,
            mailer_code
        )) FILTER (
            WHERE product_id IS NOT NULL
              AND store_id IS NOT NULL
              AND study_week IS NOT NULL
              AND display_code IS NOT NULL
              AND mailer_code IS NOT NULL
        )
    FROM staging.stg_causal_data

    UNION ALL

    SELECT
        'stg_transaction_data',
        COUNT(*),
        COUNT(*) FILTER (
            WHERE basket_id IS NULL
               OR product_id IS NULL
        ),
        COUNT(DISTINCT (
            basket_id,
            product_id
        )) FILTER (
            WHERE basket_id IS NOT NULL
              AND product_id IS NOT NULL
        )
    FROM staging.stg_transaction_data

)

SELECT
    table_name,
    total_records,
    missing_keys,
    distinct_keys,

    total_records - missing_keys - distinct_keys
        AS duplicate_records,

    CASE
        WHEN missing_keys = 0
         AND total_records = distinct_keys
        THEN 'PASS'
        ELSE 'FAIL'
    END AS status

FROM key_checks

ORDER BY table_name;