# Module 03 - Data Quality and Testing

The commercial team needs confidence that the figures presented in reports, analytical models and AI responses are reliable.

A pipeline can execute successfully while producing incorrect business results. Our validation strategy therefore checks both the structure of the data and the preservation of business measures.

## 1. Have we preserved the expected business records?

The staging process applies transformations that can change record counts.

Some changes are intentional, such as removing repeated coupon eligibility relationships. Others, such as losing transaction records during a transformation, would require investigation.

The staging and mart build scripts compare record counts against the expected values stored in our [historical baseline](../../config/historical_baseline.json).

| Dataset | Expected records |
|---|---:|
| Staging transactions | 2,595,732 |
| Staging coupon eligibility | 119,384 |
| Transaction fact | 2,595,732 |
| Coupon redemption fact | 2,318 |
| Campaign participation fact | 7,208 |

A difference is not automatically an error. It must be assessed against the intended transformation and business requirements.

Implementation: [Staging validation](../../src/build_staging.py) | [Model validation](../../src/build_models.py)

## 2. Can we trust the financial figures?

The commercial team expects revenue to remain consistent as data moves through the analytical layers.

Run the original transaction control totals:

```bash id="dqcontrol"
uv run python -m src.run_sql sql/transaction_control_totals.sql
```

| Financial measure | Expected value |
|---|---:|
| Retailer revenue | $8,057,463.08 |
| Customer expenditure | $8,014,851.54 |
| Signed retail discounts | -$1,398,334.84 |
| Signed manufacturer coupon discounts | -$42,611.54 |
| Signed coupon match discounts | -$7,575.81 |

The staging and mart build scripts reconcile financial measures against these values.

This protects against unintended changes caused by type conversions, filtering, deduplication or other transformations.

## 3. Are we counting business events correctly?

The grain established in Module 02 determines which key combinations should be unique.

```bash id="dqkeys"
uv run python -m src.run_sql sql/validate_staging_keys.sql
```

The validation checks identify missing key components and repeated key combinations across all eight staging tables.

Expected result: eight passing checks.

These checks enforce our chosen business grain. If the business definition changes, the expected keys and validation rules may also need to change.

## 4. Are the transformed values valid?

```bash id="dqstaging"
uv run python -m src.run_sql sql/validate_staging.sql
```

The staging validation script checks the transformed data against the rules established during source investigation.

A value should not be rejected simply because it is unusual. Validation rules must reflect the business meaning of the field and the assumptions documented for this project.

Implementation: [Staging validation SQL](../../sql/validate_staging.sql)

## 5. Can we trust time-based analysis?

Weekly performance and campaign analysis depend on valid temporal relationships.

Run the existing temporal validation scripts:

```bash id="dqtemporal"
uv run python -m src.run_sql sql/validate_temporal_domains.sql
uv run python -m src.run_sql sql/validate_campaign_periods.sql
uv run python -m src.run_sql sql/validate_redemption_periods.sql
```

These checks support the validity of study periods, campaign dates and redemption timing.

Incomplete observation periods are retained and documented rather than automatically treated as invalid records.

This distinction allows the business to select appropriate comparison periods without losing legitimate historical activity.

## 6. Are promotional values represented correctly?

Promotion codes must follow the source definitions so that display and mailer activity can be interpreted consistently.

```bash id="dqpromotions"
uv run python -m src.run_sql sql/validate_promotion_domains.sql
```

Valid promotion codes establish that the recorded values belong to the expected domain. They do not establish that every promotion was captured or that a promotion caused additional sales.

## 7. Do analytical joins preserve business measures?

A join can execute successfully while multiplying transaction records and inflating revenue.

Run the analytical model validation:

```bash id="dqmodels"
uv run python -m src.run_sql sql/validate_models.sql
```

The verified results are:

| Validation | Expected value |
|---|---:|
| Transaction dimension join count | 2,595,732 |
| Transaction dimension join revenue | $8,057,463.08 |
| Transaction dimension join expenditure | $8,014,851.54 |
| Unmatched mandatory transaction dimensions | 0 |
| Promotion join transaction count | 2,595,732 |
| Promotion join revenue | $8,057,463.08 |
| Transactions without promotion matches | 2,031,958 |
| Coupon dimension join count | 2,318 |
| Coupon redemption count | 2,318 |
| Unmatched coupon dimensions | 0 |

All ten checks passed during development and subsequent verification.

The unmatched promotion records are an expected data limitation rather than a validation failure. Mandatory dimension relationships, however, are expected to match.

Whether a missing relationship represents an error depends on the business requirement.

## 8. What happens when validation fails?

The ingestion, staging and mart build scripts use database transactions.

Each build stage validates its results before committing changes. If a required check fails, uncommitted changes within that stage are rolled back.

This prevents a failed build from publishing partially transformed data.

Each stage has its own transaction boundary. A failure in a later stage does not automatically reverse previously committed stages.

Implementation:

- [Ingestion](../../src/ingest.py)
- [Staging build](../../src/build_staging.py)
- [Analytical model build](../../src/build_models.py)

## 9. Documenting limitations and assumptions

Passing validation checks does not mean that the data can answer every business question.

| Known limitation | Analytical implication |
|---|---|
| Incomplete demographics | Demographic analysis may introduce selection bias |
| Missing promotion matches | Absence of promotion cannot be confirmed |
| Coupon eligibility relationships | Actual product-level redemption cannot be inferred |
| Partial observation periods | Performance comparisons require appropriate coverage |
| Missing product costs | Profitability cannot be calculated |

These limitations must remain visible throughout the analytical and AI layers.

We maintain them in the [data quality register](../../docs/data_quality_register.md), alongside our [transformation rules](../../docs/transformation_rules.md) and [testing strategy](../../docs/testing_strategy.md).

## Next

With the analytical foundation built and validated, we can begin investigating retail performance and customer purchasing behaviour.

[Module 04 - Exploratory Analysis](../04_exploratory_analysis/)

[Return to the project roadmap](../../README.md)
