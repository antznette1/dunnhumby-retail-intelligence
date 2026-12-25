# Dunnhumby Retail Intelligence — Testing Strategy

## 1. Purpose

This document defines the testing and validation
strategy for the retail intelligence warehouse.

The objective is to ensure data accuracy, consistency,
integrity, reproducibility and safe pipeline execution.

Testing will cover ingestion, staging, dimensional
models, analytical models and the semantic layer.

## 2. Testing Principles

- Tests must be reproducible.
- Expected results must be explicitly defined.
- Mandatory failures must prevent publication.
- Warnings must remain visible.
- Test results must be recorded.
- Historical baseline checks must be distinguished
  from incremental batch checks.
- Production data must not be modified by test fixtures.
- Tests must include valid and invalid input scenarios.
- Passing tests must not be interpreted as proof
  that all possible data quality issues are absent.

## 3. Test Severity

| Severity | Meaning | Pipeline Behaviour |
|---|---|---|
| ERROR | Mandatory requirement violated | Block publication |
| WARNING | Potential issue or unexpected observation | Record and investigate |
| INFO | Monitoring or descriptive result | Continue |

Accepted source limitations must be documented
rather than repeatedly treated as mandatory failures.

## 4. Test Status

| Status | Meaning |
|---|---|
| PASS | Expected condition satisfied |
| FAIL | Expected condition violated |
| WARN | Non-blocking issue identified |
| SKIP | Test not applicable or not executed |

Skipped mandatory tests must not be treated as passed.

## 5. Testing Architecture

Proposed project structure:

tests/
    unit/
    integration/
    data_quality/
    regression/
    fixtures/

sql/
    Existing profiling and validation queries

src/
    Pipeline implementation and validation utilities

Existing profiling scripts will be retained as
investigation evidence.

Reusable automated checks will be developed
from the validated business rules.

## 6. Unit Testing

Unit tests will verify individual pipeline functions.

| Test ID | Test | Expected Result |
|---|---|---|
| UT-001 | File checksum generation | Same content produces the same checksum |
| UT-002 | Changed file content | Different content produces a different checksum in test fixtures |
| UT-003 | Record hash generation | Equivalent payloads produce equivalent hashes |
| UT-004 | Changed record payload | Changed payload produces a different hash in test fixtures |
| UT-005 | Null and empty string serialisation | Distinct representations remain distinguishable where required |
| UT-006 | Source file mapping | Correct target table is selected |
| UT-007 | Batch identifier generation | Separate attempts receive distinct identifiers |
| UT-008 | Invalid file path | Controlled error is raised |
| UT-009 | Record classification | New, unchanged, changed and invalid records are classified correctly |
| UT-010 | Volatile metadata exclusion | Ingestion timestamps do not alter business payload hashes |

## 7. Ingestion Testing

| Test ID | Test | Expected Result |
|---|---|---|
| IN-001 | Source file readability | Valid files can be opened |
| IN-002 | Required columns | All required columns exist |
| IN-003 | Unexpected columns | Schema drift is detected |
| IN-004 | Duplicate column names | Invalid schema is rejected |
| IN-005 | Source record reconciliation | Parsed counts match independently established expectations |
| IN-006 | Batch registration | Ingestion attempt is recorded |
| IN-007 | Source metadata | Source file and batch references are populated |
| IN-008 | Source row position | Original record positions are retained |
| IN-009 | New records | Eligible new records are inserted |
| IN-010 | Unchanged records | Existing records are not unintentionally duplicated |
| IN-011 | Changed records | Documented correction or versioning policy is applied |
| IN-012 | Failed ingestion | Unpublished changes are rolled back |
| IN-013 | Failure audit persistence | Failure evidence survives rollback |
| IN-014 | Successful audit consistency | Success metadata agrees with committed data |
| IN-015 | Rejected record evidence | Invalid source records remain traceable |
| IN-016 | Missing source records | Absence is not interpreted as deletion without evidence |

## 8. Idempotency and Recovery Testing

| Test ID | Scenario | Expected Result |
|---|---|---|
| IR-001 | Process the same successful file twice | No unintended duplicate records |
| IR-002 | Process identical content under another filename | Replay policy detects equivalent content |
| IR-003 | Process different content under the same filename | Changed content is detected |
| IR-004 | Retry a failed batch | Batch remains eligible for processing |
| IR-005 | Fail after partial insertion | Transaction rollback preserves previous state |
| IR-006 | Fail mandatory validation | Affected batch is not published |
| IR-007 | Retry after successful commit | Business data remains unchanged |
| IR-008 | Replay staging transformations | Equivalent source snapshot produces equivalent staging data |
| IR-009 | Legitimate source duplicates | File replay prevention does not silently remove source evidence |

## 9. Candidate Key Testing

All candidate keys must be checked for completeness
and uniqueness at their intended grain.

| Table | Candidate Key |
|---|---|
| transaction_data | basket_id + product_id |
| product | product_id |
| hh_demographic | household_key |
| campaign_desc | campaign_id |
| campaign_table | household_key + campaign_id |
| coupon | coupon_upc + product_id + campaign_id |
| coupon_redempt | household_key + redemption_day + coupon_upc + campaign_id |
| causal_data | product_id + store_id + study_week + display_code + mailer_code |

The raw coupon table contains known duplicate mappings.

Coupon uniqueness is mandatory after the documented
staging deduplication.

Historical candidate keys must be revalidated
when additional batches arrive.

## 10. Referential Integrity Testing

Mandatory relationship checks:

| Source | Reference | Join Attributes |
|---|---|---|
| transaction_data | product | product_id |
| causal_data | product | product_id |
| coupon | product | product_id |
| campaign_table | campaign_desc | campaign_id |
| coupon | campaign_desc | campaign_id |
| coupon_redempt | campaign_desc | campaign_id |
| coupon_redempt | campaign_table | household_key + campaign_id |
| coupon_redempt | coupon | coupon_upc + campaign_id |

The final relationship is a membership check,
not a unique foreign key relationship.

Expected historical unmatched mandatory records: 0.

Optional demographic and promotional relationships
must be monitored without rejecting legitimate
unmatched records.

## 11. Staging Transformation Testing

| Test ID | Test | Expected Result |
|---|---|---|
| ST-001 | Column naming | Matches data dictionary |
| ST-002 | Data types | Matches staging specification |
| ST-003 | Identifier preservation | Leading zeros are retained |
| ST-004 | Whitespace normalisation | Leading and trailing whitespace removed |
| ST-005 | Empty string handling | Empty values converted to NULL |
| ST-006 | Monetary conversion | Valid DECIMAL(18,2) values |
| ST-007 | Quantity conversion | No unintended fractional rounding |
| ST-008 | Transaction time conversion | Valid HHMM converted to TIME |
| ST-009 | Relative calendar | Original study day and week preserved |
| ST-010 | Coupon deduplication | Only documented duplicate mappings removed |
| ST-011 | Promotional configurations | Distinct configurations preserved |
| ST-012 | Zero quantity preservation | Records retained |
| ST-013 | Positive retail discounts | Records retained |
| ST-014 | Raw data preservation | Original raw records remain unchanged |
| ST-015 | Unexpected conversion failures | Publication blocked and evidence recorded |
| ST-016 | Post-transformation key checks | Mandatory keys remain complete and unique |

## 12. Business Domain Testing

| Test ID | Test | Expected Result |
|---|---|---|
| BD-001 | Transaction day | Positive integer |
| BD-002 | Transaction week | Positive integer |
| BD-003 | Transaction time | Valid time of day |
| BD-004 | Historical day-week consistency | Matches validated study calendar |
| BD-005 | Campaign period | Start day does not exceed end day |
| BD-006 | Campaign type | TypeA, TypeB or TypeC |
| BD-007 | Campaign type consistency | Participation and campaign definitions agree |
| BD-008 | Redemption period | Redemption day falls within campaign validity |
| BD-009 | Display domain | Code exists in documented display domain |
| BD-010 | Mailer domain | Code exists in documented mailer domain |
| BD-011 | Causal study week | Valid integer within applicable study calendar |
| BD-012 | Monetary completeness | Required monetary values are present |
| BD-013 | Quantity validity | Valid integer quantity |

Unexpected negative quantities or unusual discount
signs require business interpretation before
automatic rejection rules are introduced.

## 13. Historical Reconciliation Tests

### 13.1. Record Counts

| Table | Raw Records | Expected Staging Records |
|---|---:|---:|
| transaction_data | 2,595,732 | 2,595,732 |
| causal_data | 36,786,524 | 36,786,524 |
| product | 92,353 | 92,353 |
| coupon | 124,548 | 119,384 |
| campaign_table | 7,208 | 7,208 |
| coupon_redempt | 2,318 | 2,318 |
| hh_demographic | 801 | 801 |
| campaign_desc | 30 | 30 |
| Total | 39,609,514 | 39,604,350 |

The expected difference of 5,164 records results
from the documented coupon deduplication.

### 13.2. Financial Control Totals

| Metric | Historical Expected Value |
|---|---:|
| Retailer sales value (USD) | 8,057,463.08 |
| Retail discounts (USD) | -1,398,334.84 |
| Total quantity | Pending baseline capture |
| Manufacturer coupon discounts | Pending baseline capture |
| Retailer coupon match discounts | Pending baseline capture |

Financial reconciliation will use the agreed
two-decimal-place monetary representation.

Control totals must be calculated consistently
across source and target layers.

### 13.3. Incremental Reconciliation

Future batches must not be validated against
fixed historical target counts.

Incremental reconciliation must compare:

- Target counts before ingestion.
- Incoming record counts.
- Inserted records.
- Unchanged records.
- Changed records.
- Duplicate classifications.
- Rejected records.
- Target counts after ingestion.
- Applicable financial control totals.

## 14. Dimensional Model Testing

| Test ID | Test | Expected Result |
|---|---|---|
| DM-001 | Dimension key uniqueness | No unintended duplicate dimension keys |
| DM-002 | Fact grain | Matches documented business grain |
| DM-003 | Mandatory foreign keys | All required references resolve |
| DM-004 | Optional dimensions | Missing attributes do not remove facts |
| DM-005 | Bridge uniqueness | One row per documented eligibility mapping |
| DM-006 | Surrogate key stability | Existing keys remain stable across reruns |
| DM-007 | Household coverage | All relevant known households represented |
| DM-008 | Study calendar | Observed day-week mappings preserved |
| DM-009 | Partial weeks | First and final observed weeks correctly flagged |
| DM-010 | Campaign dates | Original validity periods retained |
| DM-011 | Promotional reference codes | Descriptions match source documentation |
| DM-012 | Financial reconciliation | Fact totals agree with staging totals |
| DM-013 | Historical versioning | No overlapping or fabricated effective periods |

Historical versioning tests apply only when
slowly changing dimensions are implemented.

## 15. Analytical Model Testing

| Test ID | Test | Expected Result |
|---|---|---|
| AM-001 | Transaction-product join | No unintended transaction duplication |
| AM-002 | Demographic join | Unmatched transactions preserved |
| AM-003 | Promotional aggregation | Unique product-store-week grain |
| AM-004 | Promotional join | No unintended transaction fan-out |
| AM-005 | Coupon redemption counts | Product eligibility does not inflate redemptions |
| AM-006 | Campaign observation coverage | Campaign 24 has 53 of 61 observed days |
| AM-007 | Partial campaign flag | Campaign 24 identified as partially observed |
| AM-008 | Unknown promotion status | Distinguished from confirmed no promotion |
| AM-009 | TypeA coupon exposure | Individual allocations are not fabricated |
| AM-010 | Partial reporting periods | Comparisons handle incomplete periods appropriately |

## 16. Semantic Layer Testing

| Test ID | Test | Expected Result |
|---|---|---|
| SL-001 | Retailer revenue | Matches validated sales_value aggregation |
| SL-002 | Customer expenditure | Uses documented manufacturer coupon treatment |
| SL-003 | Discount metrics | Apply consistent sign conventions |
| SL-004 | Unit price | Handles zero quantities safely |
| SL-005 | Basket count | Uses distinct basket identifiers |
| SL-006 | Household count | Uses distinct household identifiers |
| SL-007 | Redemption count | Counts redemption events at their intended grain |
| SL-008 | Coupon redemption rate | Uses a valid exposure denominator |
| SL-009 | Metric consistency | Equivalent filters produce consistent results across consumers |

Detailed metric definitions will be confirmed
when implementing the semantic layer.

## 17. Regression Testing

Regression tests must cover previously discovered
data quality and modelling problems.

Priority regression scenarios:

- Exact duplicate coupon mappings.
- Coupon eligibility join fan-out.
- Promotional join fan-out.
- Scientific notation in monetary values.
- Zero-quantity transaction records.
- Positive retail discount records.
- Incorrect calendar offset.
- Partial study weeks.
- Partial campaign observation.
- Missing demographic matches.
- Missing promotional matches.
- Invalid promotional codes.
- Unknown TypeA coupon allocations.

Newly discovered defects should be accompanied
by appropriate regression tests.

## 18. Performance Testing

Performance testing will measure:

- Source ingestion duration.
- Validation execution duration.
- Staging transformation duration.
- Query execution duration.
- Database storage growth.
- Memory and temporary disk usage where measurable.

Performance baselines will be established on
the local development environment.

Performance targets will be defined after
measuring representative workloads.

Optimisation must not compromise correctness
or source traceability.

## 19. Test Data and Fixtures

Automated tests should use controlled datasets
covering both valid and invalid scenarios.

Fixtures should include:

- Missing mandatory identifiers.
- Duplicate candidate keys.
- Changed record payloads.
- Unmatched mandatory references.
- Invalid numerical values.
- Fractional integer measures.
- Scientific notation residuals.
- Invalid transaction times.
- Invalid campaign periods.
- Unknown promotional codes.
- Multiple promotional configurations.
- Coupon-to-product many-to-many relationships.

Synthetic fixtures must remain separate from
the original historical dataset.

Integration tests must use temporary or
dedicated test databases.

## 20. Test Execution and Reporting

Each automated validation should record:

- Test identifier.
- Test description.
- Pipeline stage.
- Target table.
- Batch identifier where applicable.
- Expected result.
- Observed result.
- Failed record count where applicable.
- Severity.
- Test status.
- Execution timestamp.
- Execution duration where applicable.

Mandatory failures must produce a non-zero
pipeline exit status.

Test evidence must remain available for
investigation and reproducibility.

## 21. Publication Gates

### Raw Ingestion Gate

- Source schema validation passed.
- Mandatory ingestion checks passed.
- Record reconciliation passed.
- Audit metadata consistent with committed data.

### Staging Gate

- Data type validation passed.
- Mandatory key checks passed.
- Mandatory relationship checks passed.
- Business domain validation passed.
- Record and financial reconciliation passed.

### Dimensional Model Gate

- Dimension uniqueness passed.
- Fact grain validation passed.
- Mandatory foreign key checks passed.
- Financial reconciliation passed.

### Analytical and Semantic Gate

- Join cardinality checks passed.
- Metric reconciliation passed.
- Source limitations handled appropriately.

Mandatory failures must block publication
of the affected layer.

## 22. Testing Tools

Initial implementation:

- Python standard library.
- unittest for automated Python tests.
- DuckDB for SQL validation.
- Temporary DuckDB databases for integration tests.
- SQL scripts for data reconciliation.
- Python logging for execution evidence.

Additional testing frameworks may be introduced
when justified by project requirements.

## 23. Future ML and AI Testing

Separate evaluation specifications will be
developed when machine learning and AI
components are implemented.

These will cover:

- Training and evaluation data separation.
- Temporal leakage prevention.
- Feature correctness.
- Model performance and robustness.
- Demographic coverage and fairness considerations.
- Generated SQL correctness.
- Metric definition adherence.
- Join fan-out prevention.
- Unsupported business claims.
- AI response grounding and evaluation.

These tests are not yet implemented.

## 24. Implementation Status

Initial historical profiling and manual validation
have been completed.

The automated testing framework, integration tests,
incremental ingestion tests and publication gates
remain pending implementation.

A test specification must not be marked as
implemented until the test has been written,
executed and its results recorded.

## 25. References

- docs/data_dictionary.md
- docs/data_quality_register.md
- docs/transformation_rules.md
- docs/data_model.md
- docs/ingestion_strategy.md
- Dunnhumby, The Complete Journey User Guide (2023)
