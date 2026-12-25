# Module 02 — Data Ingestion and Engineering

The commercial team wants to understand revenue performance, customer purchasing behaviour and marketing campaign activity.

Before building our analytical application, we need to understand how the available data represents these business activities and prepare it for reliable analysis.

## 1. Getting started

We use Python, SQL and DuckDB to work with approximately 39.6 million records from the Dunnhumby Complete Journey dataset.

Install the dependencies:

```bash
uv sync
```

Place the eight source CSV files in `data/raw/`.

| Dataset | Business information |
|---|---|
| transaction_data | Household purchasing activity |
| product | Product and department information |
| hh_demographic | Household characteristics |
| campaign_desc | Campaign definitions and periods |
| campaign_table | Household campaign participation |
| coupon | Coupon-product eligibility |
| coupon_redempt | Recorded coupon redemptions |
| causal_data | Recorded promotion configurations |

Start with the [source inspection script](../../archive/profiling/inspect_sources.py) and [data dictionary](../../docs/data_dictionary.md).

## 2. Loading the data

```bash
uv run python -m src.init_db
uv run python -m src.ingest
```

We create a persistent DuckDB database at `data/warehouse/retail.duckdb` and load the source records into the raw schema.

All columns are initially stored as VARCHAR to preserve source values before deciding how they should be represented. A product identifier, for example, may contain numbers without being a numerical measure.

Implementation: [Database setup](../../src/init_db.py) | [Ingestion](../../src/ingest.py)

## 3. What are we counting?

Before calculating business metrics, establish what one record represents in each dataset. A transaction line is different from a basket, just as coupon eligibility is different from coupon redemption.

```bash
uv run python -m src.run_sql archive/profiling/validate_keys.sql
```

### Coupon eligibility

```bash
uv run python -m src.run_sql archive/profiling/investigate_coupon_duplicates.sql
uv run python -m src.run_sql archive/profiling/coupon_duplicate_distribution.sql
uv run python -m src.run_sql archive/profiling/coupon_duplicates_by_campaign.sql
```

| Measure | Records |
|---|---:|
| Original coupon records | 124,548 |
| Unique eligibility combinations | 119,384 |
| Duplicate excess | 5,164 |

For this project, we assume that a coupon-product-campaign combination represents an eligibility relationship. Repeating that relationship does not create additional eligibility.

Based on this assumption, we retain one record per unique combination. If repeated records represented separate allocations or issuance events, removing them could cause information loss. In a commercial environment, this assumption should be confirmed with the data owner.

### Promotion configurations

```bash
uv run python -m src.run_sql archive/profiling/investigate_causal_duplicates.sql
uv run python -m src.run_sql archive/profiling/causal_attribute_variations.sql
uv run python -m src.run_sql archive/profiling/profile_promotion_codes.sql
```

There are 15,245 product-store-week combinations with multiple configurations.

Unlike repeated coupon eligibility records, these configurations contain differences in display or mailer attributes. We assume these differences carry business meaning and retain the detailed records.

## 4. How much revenue did the retailer generate?

### Transaction values

```bash
uv run python -m src.run_sql archive/profiling/profile_transaction_types.sql
uv run python -m src.run_sql archive/profiling/profile_transaction_values.sql
```

| Observation | Records |
|---|---:|
| Zero recorded quantity | 14,466 |
| Zero sales value | 18,879 |
| Positive retail discount | 10 |

A zero sales value could represent a free or fully discounted item. Without sufficient evidence that these records are incorrect, we retain them to avoid excluding legitimate purchasing activity.

### Financial definitions and precision

```bash
uv run python -m src.run_sql archive/profiling/profile_financial_precision.sql
uv run python -m src.run_sql archive/profiling/investigate_decimal_precision.sql
```

Using the source definitions, we establish two separate financial measures:

| Metric | Calculation |
|---|---|
| Retailer revenue | SUM(sales_value) |
| Customer expenditure | SUM(sales_value + coupon_disc) |

Manufacturer coupon discounts are recorded as negative values.

We use DECIMAL(18,2) based on the financial precision adopted for this project. Other datasets may require different precision or revenue definitions.

Product costs are unavailable, so revenue cannot be interpreted as profit.

## 5. Who are our customers?

The commercial team wants to understand purchasing behaviour across households and demographic groups.

```bash
uv run python -m src.run_sql archive/profiling/household_coverage.sql
```

| Measure | Value |
|---|---:|
| Total households | 2,500 |
| Households with demographics | 801 |
| Demographic coverage | 32.04% |
| Transaction lines without demographics | 1,168,429 |

Should households without demographics be excluded?

For total revenue analysis, excluding them would remove legitimate purchasing activity. For analysis by demographic characteristics, we may need to restrict the population and acknowledge potential selection bias.

We therefore preserve all households and record demographic availability, allowing downstream analysis to select the appropriate population.

## 6. How are marketing campaigns performing?

Before combining campaign, coupon, product and transaction information, we need to establish whether their relationships preserve the business events we intend to measure.

```bash
uv run python -m src.run_sql archive/profiling/validate_transaction_products.sql
```

See also the [relationship validation implementation](../../src/validate_relationships.py).

### Coupon redemptions

```bash
uv run python -m src.run_sql archive/profiling/coupon_join_cardinality.sql
```

| Measure | Records |
|---|---:|
| Original redemption events | 2,318 |
| Direct join to coupon eligibility | 2,198,362 |

A coupon can be eligible for multiple products. Joining redemption events directly to those products multiplies records without establishing which product was actually purchased.

We therefore model redemption events and product eligibility separately. Product-level redemption attribution would require additional linkage or allocation information.

### Promotional activity

```bash
uv run python -m src.run_sql archive/profiling/causal_join_cardinality.sql
```

| Approach | Transaction records |
|---|---:|
| Original transactions | 2,595,732 |
| Direct promotion join | 2,596,590 |
| Aggregated promotion join | 2,595,732 |

For revenue analysis, we need to preserve transaction grain. We therefore aggregate promotion configurations to product-store-week level before joining them to transactions.

The detailed configurations remain available for other analytical questions.

Missing promotion matches represent unknown information, not confirmed absence of promotion. These relationships support descriptive analysis rather than proof of causal promotional impact.

## 7. Is retail performance improving over time?

Weekly performance comparisons depend on whether the periods being compared have similar observation coverage.

```bash
uv run python -m src.run_sql archive/profiling/profile_temporal_values.sql
uv run python -m src.run_sql archive/profiling/investigate_study_calendar.sql
uv run python -m src.run_sql archive/profiling/validate_day_week_mapping.sql
uv run python -m src.run_sql archive/profiling/campaign_observation_coverage.sql
```

| Observation | Value |
|---|---:|
| Observed study days | 711 |
| Study weeks | 102 |
| Days observed in week 1 | 5 |
| Days observed in week 102 | 6 |
| Campaign 24 duration | 61 days |
| Campaign 24 observed period | 53 days |

Comparing incomplete weeks or campaigns with fully observed periods could produce misleading conclusions.

We preserve these records and include observation coverage in our analytical models so that the appropriate periods can be selected for each business question.

The dataset uses relative study days and weeks. We do not invent actual calendar dates.

## 8. Establishing control totals

Before transforming the data, establish a financial and numerical baseline against which subsequent results can be checked.

```bash
uv run python -m src.run_sql sql/transaction_control_totals.sql
```

| Metric | Expected value |
|---|---:|
| Transaction lines | 2,595,732 |
| Distinct baskets | 276,484 |
| Households | 2,500 |
| Retailer revenue | $8,057,463.08 |
| Customer expenditure | $8,014,851.54 |

These values are stored in [historical_baseline.json](../../config/historical_baseline.json).

Matching the baseline establishes consistency with the historical reference. It does not independently prove that every source record is accurate.

## 9. Building the staging layer

We now implement the decisions established during source investigation.

```bash
uv run python -m src.build_staging
```

The staging layer applies explicit data types, standardises fields, establishes financial precision and removes repeated coupon eligibility relationships under our documented business assumption.

| Layer | Records |
|---|---:|
| Raw | 39,609,514 |
| Staging | 39,604,350 |

The reduction of 5,164 records comes from coupon eligibility deduplication. Transaction counts and financial totals remain unchanged.

Implementation: [Transformation SQL](../../sql/build_staging.sql) | [Python runner](../../src/build_staging.py)

See the [transformation rules](../../docs/transformation_rules.md) and [data quality register](../../docs/data_quality_register.md) for the detailed decisions.

## 10. Building the analytical mart

The analytical model translates our business requirements into reusable data structures.

| Business requirement | Modelling decision |
|---|---|
| Revenue and product performance | Preserve basket-product transaction grain |
| Household analysis | Include households from all relevant business processes |
| Store analysis | Include stores from transactions and promotions |
| Campaign response | Preserve participating households without recorded redemptions |
| Coupon analysis | Separate redemption events from eligibility relationships |
| Promotion analysis | Aggregate configurations before transaction joins |
| Performance comparisons | Include observation coverage |

For this project, campaign response means that a participating household has at least one recorded coupon redemption. A household without recorded redemptions may still have been influenced by the campaign.

```bash
uv run python -m src.build_models
```

The mart contains nine dimensions, four fact tables, one bridge table and three analytical views.

Implementation: [Model SQL](../../sql/build_models.sql) | [Python runner](../../src/build_models.py)

See the [data model](../../docs/data_model.md) for the complete structure and relationships.

## 11. Checking the results

```bash
uv run python -m src.run_sql sql/validate_models.sql
```

All ten analytical model validation checks passed during development.

Transaction counts, revenue, customer expenditure and redemption events are preserved across the approved analytical relationships.

We now have a warehouse designed around the commercial questions established in Module 01.

The original [profiling scripts](../../archive/profiling/) document how we arrived at these decisions. They do not need to be rerun for every rebuild of the same historical dataset.

If the source data or business requirements change, the assumptions and validation baselines should be reviewed.

## Next

[Module 03 — Data Quality and Testing](../03_data_quality/)

[Return to the project roadmap](../../README.md)
