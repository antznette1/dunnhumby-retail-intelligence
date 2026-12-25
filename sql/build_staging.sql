-- ============================================================
-- DUNNHUMBY RETAIL INTELLIGENCE
-- Staging layer
--
-- Purpose:
-- Prepare reliable, consistently typed data for analytics,
-- machine learning and AI-powered retail intelligence.
--
-- Transformation decisions are documented in:
-- docs/data_dictionary.md
-- docs/transformation_rules.md
-- docs/data_quality_register.md
--
-- Original raw tables remain unchanged.
-- ============================================================

CREATE SCHEMA IF NOT EXISTS staging;


-- ============================================================
-- 1. PRODUCT
-- Grain: One record per product.
-- ============================================================

CREATE OR REPLACE TABLE staging.stg_product AS

SELECT
    NULLIF(TRIM(PRODUCT_ID), '') AS product_id,
    NULLIF(TRIM(MANUFACTURER), '') AS manufacturer,
    NULLIF(TRIM(DEPARTMENT), '') AS department,
    NULLIF(TRIM(BRAND), '') AS brand,
    NULLIF(TRIM(COMMODITY_DESC), '') AS commodity_desc,
    NULLIF(TRIM(SUB_COMMODITY_DESC), '') AS sub_commodity_desc,
    NULLIF(TRIM(CURR_SIZE_OF_PRODUCT), '') AS product_size

FROM raw.product;


-- ============================================================
-- 2. HOUSEHOLD DEMOGRAPHICS
-- Grain: One record per household with demographic data.
--
-- Preserve anonymised source classifications.
-- Do not impute missing demographic information.
-- ============================================================

CREATE OR REPLACE TABLE staging.stg_hh_demographic AS

SELECT
    NULLIF(TRIM(household_key), '') AS household_key,
    NULLIF(TRIM(classification_1), '') AS classification_1,
    NULLIF(TRIM(classification_2), '') AS classification_2,
    NULLIF(TRIM(classification_3), '') AS classification_3,
    NULLIF(TRIM(HOMEOWNER_DESC), '') AS homeowner_desc,
    NULLIF(TRIM(classification_5), '') AS classification_5,
    NULLIF(TRIM(classification_4), '') AS classification_4,
    NULLIF(TRIM(KID_CATEGORY_DESC), '') AS kid_category_desc

FROM raw.hh_demographic;


-- ============================================================
-- 3. CAMPAIGN DESCRIPTION
-- Grain: One record per campaign.
--
-- Preserve original campaign periods, including campaigns
-- extending beyond the transaction observation window.
-- ============================================================

CREATE OR REPLACE TABLE staging.stg_campaign_desc AS

SELECT
    NULLIF(TRIM(CAMPAIGN), '') AS campaign_id,
    NULLIF(TRIM(DESCRIPTION), '') AS campaign_type,

    CAST(
        NULLIF(TRIM(START_DAY), '') AS INTEGER
    ) AS start_day,

    CAST(
        NULLIF(TRIM(END_DAY), '') AS INTEGER
    ) AS end_day

FROM raw.campaign_desc;


-- ============================================================
-- 4. CAMPAIGN PARTICIPATION
-- Grain: One record per household and campaign.
-- ============================================================

CREATE OR REPLACE TABLE staging.stg_campaign_table AS

SELECT
    NULLIF(TRIM(household_key), '') AS household_key,
    NULLIF(TRIM(CAMPAIGN), '') AS campaign_id,
    NULLIF(TRIM(DESCRIPTION), '') AS campaign_type

FROM raw.campaign_table;


-- ============================================================
-- 5. COUPON PRODUCT MAPPINGS
-- Grain: One record per coupon, product and campaign.
--
-- Remove confirmed duplicate mappings.
-- Preserve all distinct eligible product mappings.
--
-- Expected duplicate records removed: 5,164.
-- ============================================================

CREATE OR REPLACE TABLE staging.stg_coupon AS

SELECT DISTINCT
    NULLIF(TRIM(COUPON_UPC), '') AS coupon_upc,
    NULLIF(TRIM(PRODUCT_ID), '') AS product_id,
    NULLIF(TRIM(CAMPAIGN), '') AS campaign_id

FROM raw.coupon;


-- ============================================================
-- 6. COUPON REDEMPTIONS
-- Grain: Household, redemption day, coupon and campaign.
--
-- A redemption does not identify the specific product
-- purchased from the coupon's eligible product list.
-- ============================================================

CREATE OR REPLACE TABLE staging.stg_coupon_redempt AS

SELECT
    NULLIF(TRIM(household_key), '') AS household_key,

    CAST(
        NULLIF(TRIM(DAY), '') AS INTEGER
    ) AS redemption_day,

    NULLIF(TRIM(COUPON_UPC), '') AS coupon_upc,
    NULLIF(TRIM(CAMPAIGN), '') AS campaign_id

FROM raw.coupon_redempt;


-- ============================================================
-- 7. PROMOTION CONFIGURATIONS
-- Grain: Product, store, study week, display and mailer.
--
-- Preserve distinct promotion configurations.
-- Multiple configurations may exist for the same
-- product, store and study week.
--
-- Display and mailer codes are categorical, not numeric.
-- ============================================================

CREATE OR REPLACE TABLE staging.stg_causal_data AS

SELECT
    NULLIF(TRIM(PRODUCT_ID), '') AS product_id,
    NULLIF(TRIM(STORE_ID), '') AS store_id,

    CAST(
        NULLIF(TRIM(WEEK_NO), '') AS INTEGER
    ) AS study_week,

    NULLIF(TRIM(display), '') AS display_code,
    NULLIF(TRIM(mailer), '') AS mailer_code

FROM raw.causal_data;


-- ============================================================
-- 8. TRANSACTIONS
-- Grain: One record per basket and product.
--
-- Monetary values are expressed in USD.
-- Use fixed-point decimals for financial accuracy.
--
-- Preserve zero quantities, zero sales and unusual
-- discount values identified during profiling.
-- ============================================================

CREATE OR REPLACE TABLE staging.stg_transaction_data AS

SELECT
    NULLIF(TRIM(household_key), '') AS household_key,
    NULLIF(TRIM(BASKET_ID), '') AS basket_id,

    CAST(
        NULLIF(TRIM(DAY), '') AS INTEGER
    ) AS study_day,

    NULLIF(TRIM(PRODUCT_ID), '') AS product_id,

    CAST(
        NULLIF(TRIM(QUANTITY), '') AS INTEGER
    ) AS quantity,

    CAST(
        NULLIF(TRIM(SALES_VALUE), '') AS DECIMAL(18, 2)
    ) AS sales_value,

    NULLIF(TRIM(STORE_ID), '') AS store_id,

    CAST(
        NULLIF(TRIM(RETAIL_DISC), '') AS DECIMAL(18, 2)
    ) AS retail_disc,

    -- Convert the original HHMM value into a TIME.
    CAST(
        SUBSTR(TRIM(TRANS_TIME), 1, 2)
        || ':'
        || SUBSTR(TRIM(TRANS_TIME), 3, 2)
        || ':00'
        AS TIME
    ) AS transaction_time,

    CAST(
        NULLIF(TRIM(WEEK_NO), '') AS INTEGER
    ) AS study_week,

    CAST(
        NULLIF(TRIM(COUPON_DISC), '') AS DECIMAL(18, 2)
    ) AS coupon_disc,

    CAST(
        NULLIF(TRIM(COUPON_MATCH_DISC), '') AS DECIMAL(18, 2)
    ) AS coupon_match_disc

FROM raw.transaction_data;