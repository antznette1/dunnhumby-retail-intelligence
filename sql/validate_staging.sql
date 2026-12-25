-- ============================================================
-- FINAL STAGING VALIDATION
--
-- Validate relationships and essential business rules.
-- Use NOT EXISTS for relationship checks to avoid join fanout.
--
-- Missing demographics and promotion matches are known
-- source limitations and are not mandatory relationship failures.
-- ============================================================

WITH validation_checks AS (

    -- Transactions must reference valid products.

    SELECT
        'Transaction product relationship' AS validation_name,
        COUNT(*) AS failed_records
    FROM staging.stg_transaction_data t
    WHERE NOT EXISTS (
        SELECT 1
        FROM staging.stg_product p
        WHERE p.product_id = t.product_id
    )

    UNION ALL

    -- Promotion configurations must reference valid products.

    SELECT
        'Promotion product relationship',
        COUNT(*)
    FROM staging.stg_causal_data c
    WHERE NOT EXISTS (
        SELECT 1
        FROM staging.stg_product p
        WHERE p.product_id = c.product_id
    )

    UNION ALL

    -- Coupon mappings must reference valid products.

    SELECT
        'Coupon product relationship',
        COUNT(*)
    FROM staging.stg_coupon c
    WHERE NOT EXISTS (
        SELECT 1
        FROM staging.stg_product p
        WHERE p.product_id = c.product_id
    )

    UNION ALL

    -- Campaign participation must reference valid campaigns.

    SELECT
        'Participation campaign relationship',
        COUNT(*)
    FROM staging.stg_campaign_table c
    WHERE NOT EXISTS (
        SELECT 1
        FROM staging.stg_campaign_desc d
        WHERE d.campaign_id = c.campaign_id
    )

    UNION ALL

    -- Coupon mappings must reference valid campaigns.

    SELECT
        'Coupon campaign relationship',
        COUNT(*)
    FROM staging.stg_coupon c
    WHERE NOT EXISTS (
        SELECT 1
        FROM staging.stg_campaign_desc d
        WHERE d.campaign_id = c.campaign_id
    )

    UNION ALL

    -- Coupon redemptions must reference valid campaigns.

    SELECT
        'Redemption campaign relationship',
        COUNT(*)
    FROM staging.stg_coupon_redempt r
    WHERE NOT EXISTS (
        SELECT 1
        FROM staging.stg_campaign_desc d
        WHERE d.campaign_id = r.campaign_id
    )

    UNION ALL

    -- Redeeming households must participate in the campaign.

    SELECT
        'Redemption household participation',
        COUNT(*)
    FROM staging.stg_coupon_redempt r
    WHERE NOT EXISTS (
        SELECT 1
        FROM staging.stg_campaign_table c
        WHERE c.household_key = r.household_key
          AND c.campaign_id = r.campaign_id
    )

    UNION ALL

    -- Redeemed coupons must exist within their campaign.
    -- This validates membership, not the purchased product.

    SELECT
        'Redemption coupon membership',
        COUNT(*)
    FROM staging.stg_coupon_redempt r
    WHERE NOT EXISTS (
        SELECT 1
        FROM staging.stg_coupon c
        WHERE c.coupon_upc = r.coupon_upc
          AND c.campaign_id = r.campaign_id
    )

    UNION ALL

    -- Validate the source study calendar.

    SELECT
        'Transaction study calendar',
        COUNT(*)
    FROM staging.stg_transaction_data
    WHERE study_day IS NULL
       OR study_week IS NULL
       OR study_day NOT BETWEEN 1 AND 711
       OR study_week NOT BETWEEN 1 AND 102
       OR study_week != ((study_day + 1) // 7) + 1

    UNION ALL

    -- Transaction times must be present.

    SELECT
        'Transaction time completeness',
        COUNT(*)
    FROM staging.stg_transaction_data
    WHERE transaction_time IS NULL

    UNION ALL

    -- Required transaction identifiers must be present.

    SELECT
        'Transaction identifier completeness',
        COUNT(*)
    FROM staging.stg_transaction_data
    WHERE household_key IS NULL
       OR store_id IS NULL

    UNION ALL

    -- Validate financial and quantity completeness.
    -- Preserve legitimate zero and unusual discount values.

    SELECT
        'Transaction measure completeness',
        COUNT(*)
    FROM staging.stg_transaction_data
    WHERE quantity IS NULL
       OR sales_value IS NULL
       OR retail_disc IS NULL
       OR coupon_disc IS NULL
       OR coupon_match_disc IS NULL

    UNION ALL

    -- Campaign periods must be logically valid.

    SELECT
        'Campaign period validity',
        COUNT(*)
    FROM staging.stg_campaign_desc
    WHERE start_day IS NULL
       OR end_day IS NULL
       OR start_day <= 0
       OR end_day < start_day

    UNION ALL

    -- Redemptions must occur within their campaign period.

    SELECT
        'Redemption period validity',
        COUNT(*)
    FROM staging.stg_coupon_redempt r
    JOIN staging.stg_campaign_desc c
        ON r.campaign_id = c.campaign_id
    WHERE r.redemption_day NOT BETWEEN
        c.start_day AND c.end_day

    UNION ALL

    -- Campaign classifications must be consistent.

    SELECT
        'Campaign type consistency',
        COUNT(*)
    FROM staging.stg_campaign_table c
    JOIN staging.stg_campaign_desc d
        ON c.campaign_id = d.campaign_id
    WHERE c.campaign_type IS NULL
       OR d.campaign_type IS NULL
       OR c.campaign_type != d.campaign_type

    UNION ALL

    -- Validate promotion study weeks.

    SELECT
        'Promotion study week validity',
        COUNT(*)
    FROM staging.stg_causal_data
    WHERE study_week IS NULL
       OR study_week NOT BETWEEN 1 AND 102

    UNION ALL

    -- Validate documented display classifications.

    SELECT
        'Display code validity',
        COUNT(*)
    FROM staging.stg_causal_data
    WHERE display_code IS NULL
       OR display_code NOT IN (
           '0', '1', '2', '3', '4',
           '5', '6', '7', '9', 'A'
       )

    UNION ALL

    -- Validate documented mailer classifications.

    SELECT
        'Mailer code validity',
        COUNT(*)
    FROM staging.stg_causal_data
    WHERE mailer_code IS NULL
       OR mailer_code NOT IN (
           '0', 'A', 'C', 'D', 'F', 'H',
           'J', 'L', 'P', 'X', 'Z'
       )

)

SELECT
    validation_name,
    failed_records,

    CASE
        WHEN failed_records = 0 THEN 'PASS'
        ELSE 'FAIL'
    END AS status

FROM validation_checks

ORDER BY validation_name;