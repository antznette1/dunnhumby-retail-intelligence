-- ============================================================
-- ANALYTICAL MODEL VALIDATION
--
-- Verify that recommended analytical joins preserve
-- business records and financial measures.
--
-- These checks will also inform our AI evaluation tests.
-- ============================================================

WITH transaction_dimensions AS (

    -- Join transactions to their descriptive dimensions.

    SELECT
        COUNT(*) AS total_records,
        SUM(t.sales_value) AS total_revenue,
        SUM(t.customer_expenditure) AS total_expenditure,

        COUNT(*) FILTER (
            WHERE p.product_id IS NULL
               OR h.household_key IS NULL
               OR s.store_id IS NULL
               OR d.study_day IS NULL
               OR w.study_week IS NULL
        ) AS unmatched_records

    FROM mart.fact_transaction t

    LEFT JOIN mart.dim_product p
        ON t.product_id = p.product_id

    LEFT JOIN mart.dim_household h
        ON t.household_key = h.household_key

    LEFT JOIN mart.dim_store s
        ON t.store_id = s.store_id

    LEFT JOIN mart.dim_study_day d
        ON t.study_day = d.study_day

    LEFT JOIN mart.dim_study_week w
        ON t.study_week = w.study_week

),

transaction_promotions AS (

    -- Join only to the aggregated promotion view.
    -- Missing promotion information remains unknown.

    SELECT
        COUNT(*) AS total_records,
        SUM(t.sales_value) AS total_revenue,

        COUNT(*) FILTER (
            WHERE p.product_id IS NULL
        ) AS unmatched_promotions

    FROM mart.fact_transaction t

    LEFT JOIN mart.agg_product_store_week_promotion p
        ON t.product_id = p.product_id
        AND t.store_id = p.store_id
        AND t.study_week = p.study_week

),

coupon_dimensions AS (

    -- Join redemption events to unique coupon identities.
    -- Do not join directly to eligible product mappings.

    SELECT
        COUNT(*) AS total_records,
        SUM(r.redemption_count) AS total_redemptions,

        COUNT(*) FILTER (
            WHERE c.coupon_upc IS NULL
               OR h.household_key IS NULL
               OR d.campaign_id IS NULL
        ) AS unmatched_records

    FROM mart.fact_coupon_redemption r

    LEFT JOIN mart.dim_coupon_campaign c
        ON r.coupon_upc = c.coupon_upc
        AND r.campaign_id = c.campaign_id

    LEFT JOIN mart.dim_household h
        ON r.household_key = h.household_key

    LEFT JOIN mart.dim_campaign d
        ON r.campaign_id = d.campaign_id

),

validation_checks AS (

    SELECT
        'Transaction dimension join count' AS validation_name,
        total_records AS actual_value,
        2595732 AS expected_value
    FROM transaction_dimensions

    UNION ALL

    SELECT
        'Transaction dimension join revenue',
        total_revenue,
        8057463.08
    FROM transaction_dimensions

    UNION ALL

    SELECT
        'Transaction dimension join expenditure',
        total_expenditure,
        8014851.54
    FROM transaction_dimensions

    UNION ALL

    SELECT
        'Unmatched transaction dimensions',
        unmatched_records,
        0
    FROM transaction_dimensions

    UNION ALL

    SELECT
        'Promotion join transaction count',
        total_records,
        2595732
    FROM transaction_promotions

    UNION ALL

    SELECT
        'Promotion join revenue',
        total_revenue,
        8057463.08
    FROM transaction_promotions

    UNION ALL

    SELECT
        'Transactions without promotion matches',
        unmatched_promotions,
        2031958
    FROM transaction_promotions

    UNION ALL

    SELECT
        'Coupon dimension join count',
        total_records,
        2318
    FROM coupon_dimensions

    UNION ALL

    SELECT
        'Coupon redemption count',
        total_redemptions,
        2318
    FROM coupon_dimensions

    UNION ALL

    SELECT
        'Unmatched coupon dimensions',
        unmatched_records,
        0
    FROM coupon_dimensions

)

SELECT
    validation_name,
    actual_value,
    expected_value,

    CASE
        WHEN actual_value = expected_value
        THEN 'PASS'
        ELSE 'FAIL'
    END AS status

FROM validation_checks;