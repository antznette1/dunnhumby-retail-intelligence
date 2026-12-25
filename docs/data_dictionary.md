# Dunnhumby Retail Intelligence — Data Dictionary

## 1. Dataset Overview

- Dataset: The Complete Journey
- Provider: Dunnhumby
- Reference documentation: The Complete Journey User Guide (2023)
- Households: 2,500
- Observed transaction days: 711
- Observed transaction weeks: 102
- Currency: USD
- Source tables: 8
- Total raw records: 39,609,514
- Database engine: DuckDB

## 2. Data Conventions

- All raw source columns are stored as VARCHAR.
- Identifiers are preserved as strings.
- Monetary values will use DECIMAL(18,2) in staging.
- Relative study days and weeks will use INTEGER.
- Transaction times will use TIME.
- Actual calendar dates will not be inferred.
- Missing values will not automatically be replaced with zero.
- Original source records will remain unchanged during staging.

## 3. Source Table Inventory

| Table | Records | Purpose |
|---|---:|---|
| transaction_data | 2,595,732 | Household purchase transactions |
| causal_data | 36,786,524 | Product display and mailer activity |
| product | 92,353 | Product reference information |
| coupon | 124,548 | Coupon-to-product eligibility mappings |
| campaign_table | 7,208 | Household campaign participation |
| coupon_redempt | 2,318 | Household coupon redemptions |
| hh_demographic | 801 | Household demographic classifications |
| campaign_desc | 30 | Campaign definitions and validity periods |


## 4. Column-Level Definitions

The following sections document the source columns,
proposed staging types, business definitions and
known limitations for each table.

### 4.1. transaction_data
Contains household purchase records at product receipt-line level.

Source reference: User Guide, page 3.

| Source Column | Staging Column | Staging Type | Business Definition |
|---|---|---|---|
| household_key | household_key | VARCHAR | Household identifier |
| BASKET_ID | basket_id | VARCHAR | Purchase occasion identifier |
| DAY | study_day | INTEGER | Relative day of purchase |
| PRODUCT_ID | product_id | VARCHAR | Product identifier |
| QUANTITY | quantity | INTEGER | Number of units purchased |
| SALES_VALUE | sales_value | DECIMAL(18,2) | Amount received by the retailer in USD |
| STORE_ID | store_id | VARCHAR | Store identifier |
| RETAIL_DISC | retail_disc | DECIMAL(18,2) | Loyalty programme discount |
| TRANS_TIME | transaction_time | TIME | Time of purchase |
| WEEK_NO | study_week | INTEGER | Relative study week |
| COUPON_DISC | coupon_disc | DECIMAL(18,2) | Manufacturer coupon discount |
| COUPON_MATCH_DISC | coupon_match_disc | DECIMAL(18,2) | Retailer matching discount |

Business notes:

- Retailer revenue differs from customer expenditure.
- Monetary values are expressed in USD.
- Actual calendar dates are unavailable.


### 4.2. product

Contains reference information about individual products.

Source reference: User Guide, page 5.

| Source Column | Staging Column | Staging Type | Business Definition |
|---|---|---|---|
| PRODUCT_ID | product_id | VARCHAR | Product identifier |
| MANUFACTURER | manufacturer | VARCHAR | Manufacturer identifier |
| DEPARTMENT | department | VARCHAR | High-level product grouping |
| BRAND | brand | VARCHAR | National or private label classification |
| COMMODITY_DESC | commodity_desc | VARCHAR | Product category |
| SUB_COMMODITY_DESC | sub_commodity_desc | VARCHAR | Product subcategory |
| CURR_SIZE_OF_PRODUCT | product_size | VARCHAR | Product package size |

Business notes:

- Product categories follow a hierarchy of department, commodity and sub-commodity.
- Package size is not available for every product.
- Package size remains a string because it may contain both quantities and units.


### 4.3. hh_demographic

Contains demographic classifications for a subset of households.

Source reference: User Guide, page 4, and actual source CSV headers.

| Source Column | Staging Column | Staging Type | Business Definition |
|---|---|---|---|
| household_key | household_key | VARCHAR | Household identifier |
| classification_1 | classification_1 | VARCHAR | Anonymised demographic classification |
| classification_2 | classification_2 | VARCHAR | Anonymised demographic classification |
| classification_3 | classification_3 | VARCHAR | Anonymised demographic classification |
| HOMEOWNER_DESC | homeowner_desc | VARCHAR | Homeownership classification |
| classification_5 | classification_5 | VARCHAR | Anonymised demographic classification |
| classification_4 | classification_4 | VARCHAR | Anonymised demographic classification |
| KID_CATEGORY_DESC | kid_category_desc | VARCHAR | Household child-category classification |

Business notes:

- Demographic information is available for 801 of 2,500 households.
- Household-level demographic coverage is 32.04%.
- Some anonymised classifications have meaningful ordering.
- Specific meanings of anonymised classifications must not be inferred.
- The source guide contains inconsistent demographic column labels. Actual CSV headers take precedence for schema definitions.


### 4.4. campaign_desc

Contains campaign definitions and their validity periods.

Source reference: User Guide, page 4.

| Source Column | Staging Column | Staging Type | Business Definition |
|---|---|---|---|
| DESCRIPTION | campaign_type | VARCHAR | Campaign classification: TypeA, TypeB or TypeC |
| CAMPAIGN | campaign_id | VARCHAR | Campaign identifier |
| START_DAY | start_day | INTEGER | First valid campaign day |
| END_DAY | end_day | INTEGER | Last valid campaign day |

Business notes:

- Campaign start and end days are relative study days.
- Campaign validity periods are treated as inclusive.
- Campaign 24 extends beyond the transaction observation window.


### 4.5. campaign_table

Identifies campaigns received by individual households.

Source reference: User Guide, page 4.

| Source Column | Staging Column | Staging Type | Business Definition |
|---|---|---|---|
| DESCRIPTION | campaign_type | VARCHAR | Campaign classification |
| household_key | household_key | VARCHAR | Household identifier |
| CAMPAIGN | campaign_id | VARCHAR | Campaign identifier |

Business notes:

- A household may receive multiple campaigns.
- A campaign may be received by multiple households.
- Campaign receipt does not establish coupon redemption or a resulting purchase.


### 4.6. coupon

Contains mappings between campaign coupons and eligible products.

Source reference: User Guide, page 5.

| Source Column | Staging Column | Staging Type | Business Definition |
|---|---|---|---|
| COUPON_UPC | coupon_upc | VARCHAR | Coupon identifier within its relevant context |
| PRODUCT_ID | product_id | VARCHAR | Product eligible for coupon redemption |
| CAMPAIGN | campaign_id | VARCHAR | Associated campaign identifier |

Business notes:

- A coupon may be redeemable against multiple products.
- A product may be eligible for multiple coupons.
- TypeA campaigns provide a pool of possible coupons.
- Each TypeA participant receives 16 personalised coupons.
- Individual TypeA coupon allocations are unavailable.
- TypeB and TypeC participants receive all coupons associated with their campaign.
- Product eligibility does not establish that a particular product was purchased.


### 4.7. coupon_redempt

Contains observed household coupon redemption records.

Source reference: User Guide, page 5.

| Source Column | Staging Column | Staging Type | Business Definition |
|---|---|---|---|
| household_key | household_key | VARCHAR | Household redeeming the coupon |
| DAY | redemption_day | INTEGER | Relative day of redemption |
| COUPON_UPC | coupon_upc | VARCHAR | Redeemed coupon identifier |
| CAMPAIGN | campaign_id | VARCHAR | Associated campaign identifier |

Business notes:

- Redemption records identify coupons used by households.
- Redemption days must fall within campaign validity periods.
- The source does not contain a direct basket or purchased-product identifier.


### 4.8. causal_data

Contains product-level promotional configurations by store and study week.

Source reference: User Guide, page 6.

| Source Column | Staging Column | Staging Type | Business Definition |
|---|---|---|---|
| PRODUCT_ID | product_id | VARCHAR | Product identifier |
| STORE_ID | store_id | VARCHAR | Store identifier |
| WEEK_NO | study_week | INTEGER | Relative study week |
| display | display_code | VARCHAR | In-store display location code |
| mailer | mailer_code | VARCHAR | Promotional mailer location code |

Business notes:

- Display and mailer codes are nominal categorical variables.
- Multiple promotional configurations may exist for a product, store and week.
- Promotional activity does not establish a causal effect on purchases.
- Missing promotional matches are treated as unknown.

#### Display Code Definitions

| Code | Description |
|---|---|
| 0 | Not on Display |
| 1 | Store Front |
| 2 | Store Rear |
| 3 | Front End Cap |
| 4 | Mid-Aisle End Cap |
| 5 | Rear End Cap |
| 6 | Side-Aisle End Cap |
| 7 | In-Aisle |
| 9 | Secondary Location Display |
| A | In-Shelf |

#### Mailer Code Definitions

| Code | Description |
|---|---|
| 0 | Not on ad |
| A | Interior page feature |
| C | Interior page line item |
| D | Front page feature |
| F | Back page feature |
| H | Wrap front feature |
| J | Wrap interior coupon |
| L | Wrap back feature |
| P | Interior page coupon |
| X | Free on interior page |
| Z | Free on front page, back page or wrap |


## 5. Reference Documentation

Dunnhumby (2023). The Complete Journey User Guide.

Local reference:
docs/source/dunnhumby - The Complete Journey User Guide.pdf

| Page | Subject |
|---|---|
| 2 | Dataset overview and table relationships |
| 3 | Transaction data and financial definitions |
| 4 | Demographics and campaign definitions |
| 5 | Products, coupons and redemptions |
| 6 | Promotional data and code definitions |
| 7–9 | Worked customer journey case study |

Column definitions are based on the source documentation
and observed CSV schemas. Staging names and data types
are project-specific engineering decisions.

