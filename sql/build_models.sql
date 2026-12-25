-- ============================================================
-- DUNNHUMBY RETAIL INTELLIGENCE
-- Analytical data model
--
-- Purpose:
-- Provide trusted analytical structures for business
-- intelligence, machine learning and AI-powered analytics.
-- ============================================================

CREATE SCHEMA IF NOT EXISTS mart;


-- ============================================================
-- DIMENSION 1: PRODUCT
-- Grain: One record per product.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_product AS

SELECT
    product_id,
    manufacturer,
    department,
    brand,
    commodity_desc,
    sub_commodity_desc,
    product_size

FROM staging.stg_product;


-- ============================================================
-- DIMENSION 2: HOUSEHOLD
-- Grain: One record per known household.
--
-- Include households from all relevant business processes.
-- Demographic information is optional.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_household AS

WITH household_universe AS (

    SELECT household_key
    FROM staging.stg_transaction_data

    UNION

    SELECT household_key
    FROM staging.stg_campaign_table

    UNION

    SELECT household_key
    FROM staging.stg_coupon_redempt

    UNION

    SELECT household_key
    FROM staging.stg_hh_demographic

)

SELECT
    h.household_key,

    d.classification_1,
    d.classification_2,
    d.classification_3,
    d.classification_4,
    d.classification_5,
    d.homeowner_desc,
    d.kid_category_desc,

    -- Explicitly identify demographic availability.
    d.household_key IS NOT NULL AS has_demographics

FROM household_universe h

LEFT JOIN staging.stg_hh_demographic d
    ON h.household_key = d.household_key;


-- ============================================================
-- DIMENSION 3: STORE
-- Grain: One record per known store.
--
-- Include stores from transactions and promotion data.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_store AS

SELECT store_id
FROM staging.stg_transaction_data

UNION

SELECT store_id
FROM staging.stg_causal_data;



-- ============================================================
-- DIMENSION 4: STUDY DAY
-- Grain: One record per observed study day.
--
-- Preserve the validated source study calendar.
-- Do not invent calendar dates or weekdays.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_study_day AS

SELECT DISTINCT
    study_day,
    study_week

FROM staging.stg_transaction_data;




-- ============================================================
-- DIMENSION 5: STUDY WEEK
-- Grain: One record per observed study week.
--
-- Identify incomplete observation periods.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_study_week AS

SELECT
    study_week,

    MIN(study_day) AS first_observed_day,

    MAX(study_day) AS last_observed_day,

    COUNT(*) AS observed_days,

    7 AS full_week_days,

    COUNT(*) < 7 AS is_partial_week,

    ROUND(
        100.0 * COUNT(*) / 7,
        2
    ) AS observation_coverage_pct

FROM mart.dim_study_day

GROUP BY study_week;



-- ============================================================
-- DIMENSION 6: CAMPAIGN
-- Grain: One record per campaign.
--
-- Preserve original campaign periods and calculate
-- their coverage within the transaction observation window.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_campaign AS

WITH observation_window AS (

    SELECT
        MIN(study_day) AS first_day,
        MAX(study_day) AS last_day

    FROM mart.dim_study_day

),

campaign_coverage AS (

    SELECT
        c.campaign_id,
        c.campaign_type,
        c.start_day,
        c.end_day,

        c.end_day - c.start_day + 1
            AS campaign_duration_days,

        GREATEST(
            0,
            LEAST(c.end_day, w.last_day)
            - GREATEST(c.start_day, w.first_day)
            + 1
        ) AS observed_days

    FROM staging.stg_campaign_desc c

    CROSS JOIN observation_window w

)

SELECT
    campaign_id,
    campaign_type,
    start_day,
    end_day,
    campaign_duration_days,
    observed_days,

    campaign_duration_days - observed_days
        AS unobserved_days,

    ROUND(
        100.0 * observed_days / campaign_duration_days,
        2
    ) AS observation_coverage_pct,

    observed_days < campaign_duration_days
        AS is_partially_observed

FROM campaign_coverage;



-- ============================================================
-- DIMENSION 7: COUPON CAMPAIGN
-- Grain: One record per coupon and campaign combination.
--
-- Separate coupon identity from eligible product mappings
-- to prevent incorrect redemption attribution.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_coupon_campaign AS

SELECT DISTINCT
    coupon_upc,
    campaign_id

FROM staging.stg_coupon;




-- ============================================================
-- DIMENSION 8: DISPLAY
-- Grain: One record per display code.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_display AS

SELECT *
FROM (
    VALUES
        ('0', 'Not on Display'),
        ('1', 'Store Front'),
        ('2', 'Store Rear'),
        ('3', 'Front End Cap'),
        ('4', 'Mid-Aisle End Cap'),
        ('5', 'Rear End Cap'),
        ('6', 'Side-Aisle End Cap'),
        ('7', 'In-Aisle'),
        ('9', 'Secondary Location Display'),
        ('A', 'In-Shelf')
) AS display_lookup (
    display_code,
    display_description
);


-- ============================================================
-- DIMENSION 9: MAILER
-- Grain: One record per mailer code.
-- ============================================================

CREATE OR REPLACE TABLE mart.dim_mailer AS

SELECT *
FROM (
    VALUES
        ('0', 'Not on ad'),
        ('A', 'Interior page feature'),
        ('C', 'Interior page line item'),
        ('D', 'Front page feature'),
        ('F', 'Back page feature'),
        ('H', 'Wrap front feature'),
        ('J', 'Wrap interior coupon'),
        ('L', 'Wrap back feature'),
        ('P', 'Interior page coupon'),
        ('X', 'Free on interior page'),
        ('Z', 'Free on front page, back page or wrap')
) AS mailer_lookup (
    mailer_code,
    mailer_description
);




-- ============================================================
-- FACT 1: TRANSACTION
-- Grain: One record per basket and product.
--
-- Monetary values are in USD.
-- Preserve original discount signs.
-- ============================================================

CREATE OR REPLACE TABLE mart.fact_transaction AS

SELECT
    basket_id,
    household_key,
    product_id,
    store_id,
    study_day,
    study_week,
    transaction_time,
    quantity,

    -- Retailer revenue.
    sales_value,

    retail_disc,
    coupon_disc,
    coupon_match_disc,

    -- Customer expenditure after manufacturer coupons.
    sales_value + coupon_disc AS customer_expenditure,

    -- Avoid division by zero.
    CASE
        WHEN quantity > 0
        THEN sales_value / quantity
        ELSE NULL
    END AS revenue_per_recorded_unit

FROM staging.stg_transaction_data;




-- ============================================================
-- FACT 2: COUPON REDEMPTION
-- Grain: Household, redemption day, coupon and campaign.
--
-- Do not assign redemptions to specific eligible products.
-- ============================================================

CREATE OR REPLACE TABLE mart.fact_coupon_redemption AS

SELECT
    household_key,
    redemption_day,
    coupon_upc,
    campaign_id,

    1 AS redemption_count

FROM staging.stg_coupon_redempt;



-- ============================================================
-- FACT 3: CAMPAIGN PARTICIPATION
-- Grain: One record per household and campaign.
--
-- Represents campaign participation, not redemption.
-- ============================================================

CREATE OR REPLACE TABLE mart.fact_campaign_participation AS

SELECT
    household_key,
    campaign_id,

    1 AS participation_count

FROM staging.stg_campaign_table;




-- ============================================================
-- FACT 4: PROMOTION CONFIGURATION
-- Grain: Product, store, week, display and mailer.
--
-- Multiple configurations may exist for the same
-- product, store and study week.
-- ============================================================

CREATE OR REPLACE TABLE mart.fact_promotion_configuration AS

SELECT
    product_id,
    store_id,
    study_week,
    display_code,
    mailer_code,

    1 AS configuration_count

FROM staging.stg_causal_data;



-- ============================================================
-- BRIDGE: COUPON PRODUCT
-- Grain: Coupon, campaign and eligible product.
--
-- Represents product eligibility, not actual purchases
-- or household-level coupon allocation.
-- ============================================================

CREATE OR REPLACE TABLE mart.bridge_coupon_product AS

SELECT
    coupon_upc,
    campaign_id,
    product_id

FROM staging.stg_coupon;



-- ============================================================
-- ANALYTICAL VIEW: PRODUCT STORE WEEK PROMOTION
-- Grain: One record per product, store and study week.
--
-- Aggregate promotion configurations before joining
-- them to transaction data.
-- ============================================================

CREATE OR REPLACE VIEW mart.agg_product_store_week_promotion AS

SELECT
    product_id,
    store_id,
    study_week,

    COUNT(*) AS promotion_configuration_count,

    COUNT(DISTINCT display_code)
        AS distinct_display_codes,

    COUNT(DISTINCT mailer_code)
        AS distinct_mailer_codes,

    BOOL_OR(display_code != '0')
        AS has_display,

    BOOL_OR(mailer_code != '0')
        AS has_mailer,

    BOOL_OR(
        display_code != '0'
        OR mailer_code != '0'
    ) AS has_recorded_promotion

FROM mart.fact_promotion_configuration

GROUP BY
    product_id,
    store_id,
    study_week;




-- ============================================================
-- ANALYTICAL VIEW: HOUSEHOLD CAMPAIGN
-- Grain: One record per participating household and campaign.
--
-- Preserve households with no recorded redemptions.
-- ============================================================

CREATE OR REPLACE VIEW mart.mart_household_campaign AS

WITH redemption_summary AS (

    SELECT
        household_key,
        campaign_id,

        COUNT(*) AS redemption_count,

        COUNT(DISTINCT coupon_upc)
            AS distinct_coupons_redeemed,

        MIN(redemption_day)
            AS first_redemption_day,

        MAX(redemption_day)
            AS last_redemption_day

    FROM mart.fact_coupon_redemption

    GROUP BY
        household_key,
        campaign_id

)

SELECT
    p.household_key,
    p.campaign_id,

    c.campaign_type,
    c.start_day,
    c.end_day,
    c.is_partially_observed,

    p.participation_count,

    COALESCE(r.redemption_count, 0)
        AS redemption_count,

    COALESCE(r.distinct_coupons_redeemed, 0)
        AS distinct_coupons_redeemed,

    COALESCE(r.redemption_count, 0) > 0
        AS has_redeemed,

    r.first_redemption_day,
    r.last_redemption_day

FROM mart.fact_campaign_participation p

JOIN mart.dim_campaign c
    ON p.campaign_id = c.campaign_id

LEFT JOIN redemption_summary r
    ON p.household_key = r.household_key
    AND p.campaign_id = r.campaign_id;





-- ============================================================
-- ANALYTICAL VIEW: CAMPAIGN COVERAGE
-- Grain: One record per campaign.
--
-- Expose campaign observation limitations.
-- ============================================================

CREATE OR REPLACE VIEW mart.mart_campaign_coverage AS

SELECT
    campaign_id,
    campaign_type,
    start_day,
    end_day,
    campaign_duration_days,
    observed_days,
    unobserved_days,
    observation_coverage_pct,
    is_partially_observed

FROM mart.dim_campaign;

