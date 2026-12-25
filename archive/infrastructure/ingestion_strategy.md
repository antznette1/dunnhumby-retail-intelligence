# Dunnhumby Retail Intelligence — Ingestion Strategy

## 1. Purpose

This document defines the ingestion architecture,
incremental loading strategy, audit requirements,
duplicate prevention, error handling and recovery
procedures for the retail intelligence warehouse.

## 2. Current Implementation

The initial historical dataset has been loaded
into DuckDB using a full-refresh ingestion process.

All eight source tables are stored in the raw schema.

Source columns are initially stored as VARCHAR
to preserve source representations and support
controlled downstream transformations.

The current ingestion process uses:

- Explicit source file mappings.
- Historical expected record counts.
- Database transactions.
- Commit on successful reconciliation.
- Rollback on ingestion failure.

Incremental ingestion and persistent audit tracking
have not yet been implemented.

## 3. Source Characteristics

The Complete Journey is a static historical dataset.

The source does not provide:

- A live change data capture feed.
- Reliable source modification timestamps.
- Explicit insert, update or delete indicators.
- Complete historical versions of reference attributes.

Incremental ingestion will be demonstrated using
controlled additional source batches.

Simulated incremental batches must be clearly
distinguished from original historical records.

## 4. Proposed Ingestion Architecture

Source files
    -> File discovery
    -> Batch registration
    -> Schema validation
    -> Temporary landing tables
    -> Record validation
    -> Incremental ingestion
    -> Reconciliation
    -> Commit or rollback
    -> Audit logging

## 5. Ingestion Policies

| Source Table | Proposed Policy | Business Key |
|---|---|---|
| transaction_data | Append new events; investigate changed existing records | basket_id + product_id |
| product | Capture incoming versions; apply reference updates downstream | product_id |
| hh_demographic | Capture incoming versions; apply reference updates downstream | household_key |
| campaign_desc | Capture incoming versions; validate campaign changes | campaign_id |
| campaign_table | Append new participation mappings | household_key + campaign_id |
| coupon | Append source mappings; deduplicate eligibility in staging | coupon_upc + product_id + campaign_id |
| coupon_redempt | Append new redemption events | household_key + redemption_day + coupon_upc + campaign_id |
| causal_data | Append distinct configurations; investigate corrections | product_id + store_id + study_week + display_code + mailer_code |

These policies are proposed and must be validated
against the characteristics of future source batches.

Historical candidate keys must not be assumed
universally valid without further testing.

## 6. Incoming Record Classification

Incoming records will be classified as:

| Classification | Meaning | Proposed Action |
|---|---|---|
| New | Business key does not exist | Insert |
| Unchanged | Business key and payload already exist | Record as unchanged or skip according to policy |
| Changed | Business key exists but payload differs | Apply documented versioning or correction policy |
| Duplicate | Repeated record within an incoming batch | Record and handle according to table-specific policy |
| Invalid | Record violates a mandatory validation rule | Preserve evidence and reject publication |

Changed transaction or redemption records must not
be silently overwritten.

The absence of a previously observed record from
a new batch does not establish a source deletion.

## 7. Raw Data Preservation

The raw layer must retain source evidence.

- Original source files remain unchanged.
- Existing historical records must not be silently overwritten.
- Source values remain available in their original representation.
- Confirmed business-level deduplication occurs in staging.
- File-level replay prevention must not remove legitimate
  repeated records contained within a source file.
- Incoming corrections must be traceable to their source batch.

## 8. Batch Metadata

The following metadata will be attached to newly
ingested raw records.

| Attribute | Proposed Type | Purpose |
|---|---|---|
| _batch_id | VARCHAR | Unique ingestion batch identifier |
| _source_file | VARCHAR | Source filename or relative path |
| _source_row_number | BIGINT | Original data-record position within the source file |
| _ingested_at | TIMESTAMPTZ | Ingestion timestamp |
| _record_hash | VARCHAR | Deterministic fingerprint of the source payload |

Record hashes must exclude ingestion timestamps
and other volatile operational metadata.

Hash generation must use consistent column ordering
and unambiguous value serialisation.

Source row numbers must be captured before
filtering, deduplication or reordering.

Existing historical records must not receive
fabricated ingestion timestamps or source row
numbers during metadata migration.

## 9. Audit Schema

Operational metadata will be maintained separately
from business data.

Proposed schema:

audit

Proposed audit tables:

### 9.1. audit.ingestion_batch

One record per ingestion attempt.

| Attribute | Proposed Type |
|---|---|
| batch_id | VARCHAR |
| started_at | TIMESTAMPTZ |
| completed_at | TIMESTAMPTZ |
| status | VARCHAR |
| pipeline_version | VARCHAR |
| error_message | VARCHAR |

### 9.2. audit.ingestion_file

One record per source file within an ingestion attempt.

| Attribute | Proposed Type |
|---|---|
| batch_id | VARCHAR |
| source_file | VARCHAR |
| target_table | VARCHAR |
| file_checksum | VARCHAR |
| source_records | BIGINT |
| inserted_records | BIGINT |
| unchanged_records | BIGINT |
| changed_records | BIGINT |
| rejected_records | BIGINT |
| status | VARCHAR |

Record classification and insertion counts must
be defined clearly to avoid double counting.

### 9.3. audit.validation_result

One record per executed validation check.

| Attribute | Proposed Type |
|---|---|
| batch_id | VARCHAR |
| table_name | VARCHAR |
| validation_name | VARCHAR |
| expected_result | VARCHAR |
| observed_result | VARCHAR |
| failed_records | BIGINT |
| severity | VARCHAR |
| status | VARCHAR |
| checked_at | TIMESTAMPTZ |

## 10. File Integrity

Source files will be fingerprinted using SHA-256.

The checksum will be used to:

- Identify previously processed file content.
- Detect changes to source files.
- Support ingestion replay prevention.
- Maintain traceability between source files and batches.

File identity must include the target dataset
or table as well as the checksum.

Only successfully committed files qualify
for automatic replay prevention.

Failed files must remain eligible for retry.

## 11. Idempotency

Processing the same successfully ingested source
file more than once must not introduce unintended
duplicate records.

Idempotency will be supported through:

- Source file checksums.
- Successful batch history.
- Business key validation.
- Deterministic record hashes.
- Explicit ingestion policies.
- Transactional execution.

A retry may create a new audit attempt without
changing previously committed business records.

## 12. Schema Drift

Incoming files must be checked against expected
source schemas before publication.

Validation includes:

- Required column names.
- Missing columns.
- Unexpected columns.
- Duplicate column names.
- File readability.
- Expected value formats.

Unexpected schema changes must be investigated.

New columns must not be silently discarded.

Approved schema changes require updates to
the data dictionary and transformation rules.

## 13. Error Handling

Mandatory failures include:

- Unreadable source files.
- Missing required columns.
- Invalid mandatory identifiers.
- Unexpected key conflicts.
- Failed mandatory relationship checks.
- Failed reconciliation checks.

The initial implementation will use a strict
batch-level publication policy.

A batch with mandatory failures will not be
partially published.

Invalid record evidence must remain available
for investigation.

Rejected records and failed source files must
not be silently deleted.

## 14. Transaction Management

Ingestion changes must be executed within
database transactions.

Successful processing:

BEGIN
    Load and validate data
    Apply approved ingestion changes
    Reconcile results
    Record committed success
COMMIT

Failed processing:

BEGIN
    Attempt ingestion
    Detect mandatory failure
ROLLBACK

Persist failure details separately.

Failure audit records must survive rollback.

Committed success metadata must remain
consistent with committed data changes.

## 15. Recovery and Retry

A failed batch must be recoverable without
damaging previously committed records.

Recovery procedure:

1. Identify the failed ingestion attempt.
2. Review the validation results and error message.
3. Inspect the original source file.
4. Correct the source or pipeline issue.
5. Retry the batch.
6. Reconcile the resulting records.
7. Record the final processing outcome.

The retry must not introduce unintended duplicates.

## 16. Reconciliation

Historical baseline checks apply to the
original source snapshot.

Future batch checks must use the actual
incoming record counts and expected changes.

Reconciliation must cover:

- Source record counts.
- Incoming record classifications.
- Inserted record counts.
- Changed record counts.
- Rejected record counts.
- Target record counts before and after ingestion.
- Applicable financial control totals.
- Mandatory relationship integrity.

For append-only processing, the increase in
target records must equal the number of
successfully inserted records.

## 17. Historical Change Management

Reference attributes may change over time.

Potential downstream policies include:

- SCD Type 1: retain the latest attribute value.
- SCD Type 2: retain historical attribute versions.

The appropriate policy will be selected according
to analytical requirements.

The original historical dataset does not provide
sufficient information to reconstruct past
attribute changes.

Historical effective dates must not be fabricated.

Ingestion timestamps represent warehouse processing
time rather than necessarily representing the
business-effective time of a source change.

## 18. Implementation Plan

Phase 1:
Create the audit schema and audit tables.

Phase 2:
Implement source file fingerprinting and
batch registration.

Phase 3:
Implement source schema validation.

Phase 4:
Implement temporary landing tables and
record classification.

Phase 5:
Implement table-specific ingestion policies.

Phase 6:
Implement transactional reconciliation,
failure logging and retry behaviour.

Phase 7:
Simulate incremental source batches and
validate repeatability.

Phase 8:
Integrate ingestion with staging transformations.

## 19. Implementation Status

This document describes the proposed
incremental ingestion architecture.

The existing historical full-refresh ingestion
remains the current implemented process.

Incremental ingestion must not be marked complete
until implementation, validation, replay and
failure recovery tests have passed.

## 20. References

- docs/data_dictionary.md
- docs/data_quality_register.md
- docs/transformation_rules.md
- docs/data_model.md
- docs/testing_strategy.md
- Dunnhumby, The Complete Journey User Guide (2023)
