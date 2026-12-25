# Dunnhumby Retail Intelligence — Data Model

## 1. Purpose

This document defines the source table grains,
candidate keys, relationships, join restrictions
and proposed dimensional architecture.

The design is based on historical profiling results
and the official Dunnhumby User Guide (2023).

## 2. Source Table Grains and Candidate Keys

| Table | Grain | Validated or Proposed Candidate Key |
|---|---|---|
| transaction_data | One product purchase line within a basket | basket_id + product_id |
| product | One product | product_id |
| hh_demographic | One household demographic profile | household_key |
| campaign_desc | One campaign definition | campaign_id |
| campaign_table | One household-campaign participation record | household_key + campaign_id |
| coupon | One coupon-product eligibility mapping within a campaign | coupon_upc + product_id + campaign_id |
| coupon_redempt | One recorded household coupon redemption | household_key + redemption_day + coupon_upc + campaign_id |
| causal_data | One promotional configuration for a product, store and week | product_id + store_id + study_week + display_code + mailer_code |

Candidate keys are based on the historical dataset.

The coupon candidate key becomes unique after the
documented removal of 5,164 exact duplicate mappings.

All candidate keys must be revalidated when new
data arrives.

## 3. Source Relationships

| Source Table | Referenced Table | Join Attributes | Relationship |
|---|---|---|---|
| transaction_data | product | product_id | Many-to-one |
| transaction_data | hh_demographic | household_key | Many-to-zero-or-one |
| causal_data | product | product_id | Many-to-one |
| coupon | product | product_id | Many-to-one |
| campaign_table | campaign_desc | campaign_id | Many-to-one |
| campaign_table | hh_demographic | household_key | Many-to-zero-or-one |
| coupon | campaign_desc | campaign_id | Many-to-one |
| coupon_redempt | campaign_desc | campaign_id | Many-to-one |
| coupon_redempt | campaign_table | household_key + campaign_id | Many-to-one |
| coupon_redempt | coupon | coupon_upc + campaign_id | Potentially many-to-many |
| transaction_data | causal_data | product_id + store_id + study_week | Potentially many-to-many |

All eight tested mandatory relationship checks passed
during historical profiling.

The coupon redemption-to-coupon relationship was
validated as a membership check rather than a
unique foreign key relationship.

Demographic and promotional relationships are optional.

## 4. Join Restrictions

### 4.1. Transaction and Product

Transactions may be joined to product information
using product_id.

Product identifiers must remain unique to prevent
transaction duplication.

### 4.2. Transaction and Household Demographics

Use a LEFT JOIN when demographic attributes are
required for general transaction analysis.

Historical coverage:

- Purchasing households: 2,500.
- Households with demographics: 801.
- Households without demographics: 1,699.
- Household coverage: 32.04%.
- Transaction-level coverage: approximately 54.99%.

Missing demographic information must not result
in transaction exclusion unless the analysis
explicitly requires a demographic subset.

### 4.3. Coupon Redemption and Product Eligibility

A coupon may be redeemable against multiple products.

A direct join between raw coupon redemption records
and coupon eligibility mappings expands 2,318
redemption records to 2,198,362 rows.

After removing exact duplicate coupon mappings,
the same join would produce 2,196,662 rows.

Coupon redemption events must remain separate
from product eligibility mappings.

Eligible products must not be interpreted as
confirmed purchased products.

### 4.4. Transaction and Promotional Data

Promotional records are not unique at the
product-store-week grain.

Historical profiling identified:

- 15,245 repeated product-store-week combinations.
- Each repeated combination contains two distinct
  promotional configurations.
- No redundant attribute records within these groups.

A direct LEFT JOIN to transactions introduces
858 additional transaction rows.

Promotional data must be aligned to the required
analytical grain before joining.

Missing promotional matches must remain unknown
rather than being classified as no promotion.

## 5. Proposed Dimensional Architecture

The warehouse will use multiple fact tables with
shared dimensions and bridge tables.

Each fact table will retain its own business grain.

### 5.1. Proposed Fact Tables

| Table | Grain | Purpose |
|---|---|---|
| fact_transaction | One product purchase line within a basket | Sales, quantities and discounts |
| fact_coupon_redemption | One recorded household coupon redemption | Coupon redemption analysis |
| fact_campaign_participation | One household-campaign participation record | Campaign participation analysis |
| fact_promotion_configuration | One product-store-week-display-mailer configuration | Detailed promotional activity |

Campaign participation is a factless fact table.

Promotional configurations are preserved at their
validated detailed grain.

### 5.2. Proposed Dimension Tables

| Table | Grain | Purpose |
|---|---|---|
| dim_product | One product | Product hierarchy and attributes |
| dim_household | One known household | Household identity and available demographics |
| dim_store | One known store | Store identity |
| dim_study_day | One observed study day | Relative calendar attributes |
| dim_study_week | One known study week | Weekly reporting periods |
| dim_campaign | One campaign | Campaign type and validity dates |
| dim_coupon_campaign | One coupon-campaign combination | Campaign-specific coupon reference |
| dim_display | One documented display code | Display descriptions |
| dim_mailer | One documented mailer code | Mailer descriptions |

Household and store dimensions will be derived
from distinct identifiers across relevant staging
tables.

No unsupported household or store attributes
will be fabricated.

The observed transaction calendar contains
711 days and 102 weeks.

Campaign dates beyond the transaction observation
window must remain available in dim_campaign.

Redemption dates outside the observed transaction
calendar must be checked before finalising
dim_study_day coverage.

### 5.3. Proposed Bridge Tables

| Table | Grain | Purpose |
|---|---|---|
| bridge_coupon_product | One coupon-campaign-product eligibility mapping | Resolve coupon-product many-to-many relationships |

The bridge table describes product eligibility,
not actual coupon allocation or product purchase.

### 5.4. Proposed Analytical Models

| Table | Grain | Purpose |
|---|---|---|
| agg_product_store_week_promotion | One product-store-week combination | Grain-aligned promotional features |
| mart_campaign_coverage | One campaign | Transaction observation coverage |
| mart_household_campaign | One household-campaign combination | Campaign participation and redemption metrics |

These are proposed models and will be implemented
according to confirmed analytical requirements.

## 6. Calendar Design

The historical study calendar follows:

- Week 1: Days 1–5.
- Weeks 2–101: Seven observed days each.
- Week 102: Days 706–711.

Validated historical relationship:

study_week = ((study_day + 1) // 7) + 1

The source mapping remains authoritative.

Partial weeks must be identifiable in analytical models.

Actual calendar dates and weekday names must not
be inferred without a confirmed calendar origin.

## 7. Key Management

Natural source identifiers will be preserved
as VARCHAR.

Composite candidate keys will be validated
before dimensional modelling.

Surrogate keys may be introduced where required
for dimensional joins or historical versioning.

Surrogate key generation must be deterministic
or persistently managed across pipeline runs.

No surrogate key may replace the original
business identifier in the source lineage.

## 8. Historical Change Management

The initial dataset is a historical snapshot.

The source does not provide a complete history
of changes to product or demographic attributes.

Slowly changing dimension policies will be
defined before implementing incremental
dimension updates.

Historical versions must not be fabricated.

## 9. Model Validation Requirements

- Validate dimension key completeness and uniqueness.
- Validate fact table grains.
- Validate mandatory foreign key relationships.
- Preserve optional relationships.
- Validate bridge table uniqueness.
- Prevent unintended fact table duplication.
- Reconcile transaction counts and financial totals.
- Validate campaign observation coverage.
- Validate promotional aggregation grain.
- Validate joins before publishing analytical models.

## 10. Business Limitations

- Demographic information is incomplete.
- TypeA individual coupon allocations are unavailable.
- Coupon eligibility does not establish product purchase.
- Promotional exposure does not establish causation.
- Missing promotional matches do not establish
  absence of promotion.
- Campaign 24 extends beyond the transaction window.
- The first and final study weeks are partial.
- Actual calendar dates are unavailable.

## 11. Implementation Status

This document describes the proposed logical
and dimensional architecture.

Dimensional tables, bridge tables, surrogate keys
and analytical models have not yet been implemented.

Final physical schemas will be confirmed during
implementation and validation.

## 12. References

- docs/data_dictionary.md
- docs/data_quality_register.md
- docs/transformation_rules.md
- docs/ingestion_strategy.md
- docs/testing_strategy.md
- Dunnhumby, The Complete Journey User Guide (2023)
