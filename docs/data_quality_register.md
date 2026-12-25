# Dunnhumby Retail Intelligence — Data Quality Register

## 1. Purpose

This register documents data quality findings, source
limitations, validation results and proposed resolutions
identified during initial warehouse profiling.

The raw data remains unchanged. Approved transformations
will be implemented in the staging and analytical layers.

## 2. Status Definitions

| Status | Meaning |
|---|---|
| Validated | Validation completed successfully |
| Investigated | Finding understood sufficiently to proceed |
| Pending implementation | Treatment identified but not implemented |
| Accepted limitation | Source limitation that cannot be corrected reliably |
| Open | Further business interpretation required |

## 3. Data Quality Findings

| ID | Finding | Evidence | Proposed Treatment | Status |
|---|---|---|---|---|
| DQ-001 | Exact duplicate coupon mappings | 5,164 excess records | Deduplicate eligibility mappings in staging | Pending implementation |
| DQ-002 | Multiple causal configurations | 15,245 repeated product-store-week keys | Preserve distinct promotional configurations | Pending implementation |
| DQ-003 | Limited household demographic coverage | 801 of 2,500 households | Preserve unmatched households | Accepted limitation |
| DQ-004 | Potential demographic selection bias | Demographic households average 1,781.9 transaction lines versus 687.7 for other households | Report coverage and assess representativeness | Accepted limitation |
| DQ-005 | Coupon join fan-out | Direct raw join expands 2,318 redemptions to 2,198,362 rows | Separate redemption events from product eligibility mappings | Pending implementation |
| DQ-006 | Causal join fan-out | Direct left join produces 858 additional transaction rows | Align promotional grain before joining | Pending implementation |
| DQ-007 | Incomplete promotional matches | 2,031,958 unmatched transaction records | Preserve transactions and classify promotional status as unknown | Accepted limitation |
| DQ-008 | Mandatory relationship integrity | All eight tested mandatory relationships passed | Retain automated relationship checks | Validated |
| DQ-009 | Misleading decimal-place counts | Scientific notation was counted as fractional digits | Interpret numeric values rather than string length alone | Investigated |
| DQ-010 | Negligible financial residuals | Extremely small values consistent with floating-point artefacts | Normalise monetary values to DECIMAL(18,2) | Pending implementation |
| DQ-011 | Zero quantities and sales values | 14,466 zero quantities and 18,879 normalised zero sales values | Retain records and protect unit-price calculations | Open |
| DQ-012 | Positive retail discounts | 10 positive values after decimal normalisation | Retain without assuming invalidity | Open |
| DQ-013 | Incorrect initial calendar assumption | 694,450 apparent mismatches reduced to zero after correcting the rule | Preserve validated source calendar mapping | Validated |
| DQ-014 | Partial study weeks | Week 1 has five days; Week 102 has six days | Flag partial weeks in analytical models | Pending implementation |
| DQ-015 | Transaction time format | All 2,595,732 transaction times are valid HHMM values | Convert to TIME in staging | Pending implementation |
| DQ-016 | Partial campaign observation | Campaign 24 has 53 of 61 days within the transaction window | Retain original dates and flag incomplete coverage | Accepted limitation |
| DQ-017 | Alphanumeric promotional codes | Display and mailer contain numeric and alphabetic categories | Preserve as VARCHAR | Pending implementation |
| DQ-018 | Promotional domain validity | All 36,786,524 causal records passed documented code validation | Retain domain checks | Validated |
| DQ-019 | Unknown TypeA coupon allocations | Specific personalised coupon allocations are unavailable | Restrict household-level coupon exposure calculations | Accepted limitation |
| DQ-020 | Revenue and expenditure differ | Manufacturer coupons are reimbursed to the retailer | Define separate financial metrics | Pending implementation |
| DQ-021 | Source documentation inconsistency | Incorrect demographic column labels on page 4 of the user guide | Use observed CSV headers and avoid unsupported interpretations | Investigated |

## 4. Validation Summary

| Validation Area | Result |
|---|---|
| Historical ingestion | All eight source tables loaded |
| Candidate key validation | Seven tables passed revised key checks; coupon duplicates identified |
| Mandatory referential integrity | All eight tested relationships passed |
| Numerical conversion | No conversion failures in tested transaction measures |
| Numerical completeness | No missing values in tested transaction measures |
| Temporal validity | All transaction records passed |
| Day-week consistency | All transaction records passed corrected rule |
| Campaign period validity | All 30 campaigns passed |
| Redemption period validity | All 2,318 redemptions passed |
| Promotional domain validity | All 36,786,524 records passed |

## 5. Reconciliation Baseline

| Metric | Expected Value |
|---|---:|
| Total raw records | 39,609,514 |
| Transaction records | 2,595,732 |
| Product records | 92,353 |
| Causal records | 36,786,524 |
| Raw coupon mappings | 124,548 |
| Distinct coupon mappings | 119,384 |
| Campaign participation records | 7,208 |
| Coupon redemption records | 2,318 |
| Household demographic records | 801 |
| Campaign definitions | 30 |
| Distinct purchasing households | 2,500 |
| Retailer sales value (USD) | 8,057,463.08 |
| Retail discounts (USD) | -1,398,334.84 |

Financial control totals use the agreed two-decimal-place
monetary representation.

## 6. Outstanding Business Questions

- What business processes produce zero-quantity transaction lines?
- What explains the positive retail discount values?
- What upstream process introduced exact duplicate coupon mappings?
- Why do some product-store-week combinations contain multiple
  promotional configurations?

These questions do not prevent staging implementation.
Affected records will be preserved or treated according
to the documented transformation rules.

## 7. Evidence Sources

Evidence is derived from:

- Historical source inspection.
- Warehouse ingestion results.
- Candidate key validation scripts.
- Referential integrity validation scripts.
- Duplicate and join cardinality investigations.
- Numerical and temporal profiling scripts.
- Campaign and promotional domain validation scripts.
- Dunnhumby, The Complete Journey User Guide (2023).

Validation scripts are maintained in the sql/ and src/
directories of the project.

## 8. Maintenance Policy

- Record new findings with unique identifiers.
- Retain evidence supporting each finding.
- Document the proposed resolution.
- Do not mark transformations as implemented until
  implementation and reconciliation tests have passed.
- Revalidate quality expectations when new batches arrive.
