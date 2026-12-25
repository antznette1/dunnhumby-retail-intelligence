# Dunnhumby Retail Intelligence — Transformation Rules

## 1. Purpose

This document defines the transformations required to
convert raw source data into consistent, typed and
validated staging tables.

Transformation decisions are based on the data dictionary,
data quality register, source documentation and historical
profiling results.

## 2. Transformation Architecture

Source CSV files
    -> Raw tables
    -> Staging tables
    -> Dimensional models
    -> Semantic layer
    -> Analytics and AI applications

The raw layer preserves source records.

The staging layer standardises column names, data types,
formats and confirmed duplicate mappings.

Business aggregations and analytical calculations belong
in the dimensional and semantic layers.

## 3. General Transformation Rules

| Rule ID | Transformation | Requirement |
|---|---|---|
| TR-001 | Column naming | Use consistent snake_case names defined in the data dictionary |
| TR-002 | Whitespace | Remove leading and trailing whitespace from source strings |
| TR-003 | Missing values | Convert empty strings to NULL |
| TR-004 | Identifiers | Preserve identifiers as VARCHAR, including leading zeros |
| TR-005 | Monetary values | Convert to DECIMAL(18,2) |
| TR-006 | Integer measures | Convert validated integer measures to INTEGER |
| TR-007 | Relative time | Preserve study day and week as INTEGER |
| TR-008 | Transaction time | Convert validated HHMM strings to TIME |
| TR-009 | Source preservation | Do not modify raw records during staging |
| TR-010 | Conversion failures | Fail validation and investigate unexpected conversion errors |
| TR-011 | Missing categories | Do not automatically replace missing categories with zero |
| TR-012 | Deduplication | Apply only explicitly documented deduplication rules |
| TR-013 | Reconciliation | Validate transformed record counts and control totals |
| TR-014 | Repeatability | Reprocessing the same source snapshot must produce equivalent staging data |

## 4. Staging Table Inventory

| Raw Table | Staging Table | Expected Historical Records |
|---|---|---:|
| raw.transaction_data | staging.stg_transaction_data | 2,595,732 |
| raw.product | staging.stg_product | 92,353 |
| raw.hh_demographic | staging.stg_hh_demographic | 801 |
| raw.campaign_desc | staging.stg_campaign_desc | 30 |
| raw.campaign_table | staging.stg_campaign_table | 7,208 |
| raw.coupon | staging.stg_coupon | 119,384 |
| raw.coupon_redempt | staging.stg_coupon_redempt | 2,318 |
| raw.causal_data | staging.stg_causal_data | 36,786,524 |

Expected counts apply to the initial historical dataset.
Future ingestion batches require independent reconciliation.

## 5. Table-Specific Transformation Rules

### 5.1. transaction_data

- Standardise column names according to the data dictionary.
- Preserve household, basket, product and store identifiers.
- Convert quantity to INTEGER.
- Convert all four monetary attributes to DECIMAL(18,2).
- Normalise negligible floating-point residuals to zero
  through decimal conversion.
- Preserve the original study day and study week.
- Convert transaction time from HHMM to TIME.
- Retain zero-quantity and zero-sales records.
- Retain positive retail discount values.
- Do not reverse discount signs in staging.
- Do not infer actual calendar dates.
- Preserve all historical transaction records.

Validation requirements:

- Candidate key: basket_id + product_id.
- Candidate key must be complete and unique.
- Product references must exist.
- Transaction times must be valid.
- Study days and weeks must follow the validated calendar.
- Financial control totals must reconcile.

### 5.2. product

- Preserve product identifiers as VARCHAR.
- Preserve manufacturer codes as VARCHAR.
- Standardise descriptive column names.
- Trim descriptive attributes.
- Convert empty descriptive values to NULL.
- Preserve package size as VARCHAR.
- Do not infer missing package sizes.
- Preserve the source product hierarchy.

Validation requirements:

- product_id must be complete and unique.
- Historical record count must remain unchanged.

### 5.3. hh_demographic

- Preserve household identifiers.
- Standardise column names.
- Preserve anonymised classification values.
- Retain meaningful category ordering where documented.
- Do not infer the meaning of anonymised classifications.
- Do not fabricate demographic information.
- Do not automatically impute missing classifications.

Validation requirements:

- household_key must be complete and unique.
- Historical record count must remain unchanged.

### 5.4. campaign_desc

- Preserve campaign identifiers as VARCHAR.
- Rename DESCRIPTION to campaign_type.
- Convert START_DAY and END_DAY to INTEGER.
- Preserve original campaign validity periods.
- Do not truncate campaigns to the transaction window.

Validation requirements:

- campaign_id must be complete and unique.
- Start and end days must be positive integers.
- Start day must not exceed end day.
- Campaign types must match documented categories.

### 5.5. campaign_table

- Preserve household and campaign identifiers.
- Standardise campaign type naming.
- Preserve household campaign participation records.
- Do not infer individual coupon allocation.

Validation requirements:

- Candidate key: household_key + campaign_id.
- Candidate key must be complete and unique.
- Campaign references must exist.
- Campaign type should agree with campaign_desc.

### 5.6. coupon

- Preserve coupon UPC, product and campaign identifiers.
- Preserve leading zeros in identifiers.
- Remove exact duplicate eligibility mappings.
- Retain distinct coupon-to-product relationships.
- Do not deduplicate using coupon_upc alone.
- Do not interpret eligible products as purchased products.

Deduplication key:

coupon_upc + product_id + campaign_id

Historical reconciliation:

| Metric | Expected Value |
|---|---:|
| Raw records | 124,548 |
| Duplicate records removed | 5,164 |
| Staging records | 119,384 |

Validation requirements:

- Deduplicated candidate key must be complete and unique.
- Product references must exist.
- Campaign references must exist.

### 5.7. coupon_redempt

- Preserve household, coupon and campaign identifiers.
- Rename DAY to redemption_day.
- Convert redemption_day to INTEGER.
- Preserve all observed redemption records.
- Do not assign a purchased product or basket without
  supporting evidence.

Validation requirements:

- Candidate key:
  household_key + redemption_day + coupon_upc + campaign_id.
- Candidate key must be complete and unique.
- Campaign references must exist.
- Household campaign participation must exist.
- Coupon and campaign combinations must exist in the
  coupon eligibility data.
- Redemption days must fall within campaign periods.

### 5.8. causal_data

- Preserve product and store identifiers.
- Convert WEEK_NO to INTEGER and rename to study_week.
- Preserve display and mailer codes as VARCHAR.
- Retain all distinct promotional configurations.
- Do not remove records merely because product, store
  and week combinations repeat.
- Do not aggregate categorical codes numerically.
- Do not infer promotion absence from missing matches.

Validation requirements:

- Candidate key:
  product_id + store_id + study_week
  + display_code + mailer_code.
- Candidate key must be complete and unique.
- Product references must exist.
- Display and mailer codes must match the documented domains.
- Historical record count must remain unchanged.

## 6. Analytical Layer Rules

The following transformations belong in downstream
dimensional or analytical models rather than staging.

| Rule | Requirement |
|---|---|
| AR-001 | Align promotional data to the required analytical grain before joining to transactions |
| AR-002 | Keep coupon redemption events separate from product eligibility mappings |
| AR-003 | Preserve households without demographic information |
| AR-004 | Build a study-day dimension from validated temporal mappings |
| AR-005 | Identify partial study weeks |
| AR-006 | Calculate campaign observation coverage |
| AR-007 | Flag partially observed campaigns |
| AR-008 | Define retailer revenue separately from customer expenditure |
| AR-009 | Protect unit-price calculations against division by zero |
| AR-010 | Restrict TypeA household-level coupon exposure calculations |
| AR-011 | Distinguish unknown promotional status from confirmed absence of promotion |
| AR-012 | Avoid unsupported causal claims about promotional effectiveness |

## 7. Error Handling

- Unexpected conversion failures must be reported.
- Invalid mandatory keys must be reported.
- Unexpected duplicate keys must be investigated.
- Failed mandatory relationship checks must be reported.
- Unexpected categorical values must be investigated.
- Failed mandatory validation must prevent publication
  of the affected staging build.
- Raw source records must remain available for investigation.
- No records may be silently discarded.

## 8. Historical Reconciliation Requirements

| Metric | Expected Value |
|---|---:|
| Transaction records | 2,595,732 |
| Retailer sales value (USD) | 8,057,463.08 |
| Retail discounts (USD) | -1,398,334.84 |
| Distinct coupon mappings | 119,384 |
| Causal records | 36,786,524 |
| Campaign definitions | 30 |
| Coupon redemption records | 2,318 |

Additional quantity and discount control totals will be
captured before staging implementation.

## 9. Implementation Status

All transformation rules are currently design specifications.

A rule is considered implemented only when:

1. The transformation code has been written.
2. The transformation has executed successfully.
3. Relevant validation tests have passed.
4. Record counts and control totals have reconciled.

## 10. References

- docs/data_dictionary.md
- docs/data_quality_register.md
- docs/data_model.md
- Dunnhumby, The Complete Journey User Guide (2023)
