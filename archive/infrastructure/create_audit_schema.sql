-- Create operational audit infrastructure.
-- These tables track ingestion attempts, source files
-- and validation results independently of business data.
--
-- IF NOT EXISTS allows safe repeated initialisation.

CREATE SCHEMA IF NOT EXISTS audit;


-- One record per ingestion attempt.

CREATE TABLE IF NOT EXISTS audit.ingestion_batch (

    batch_id VARCHAR PRIMARY KEY,

    started_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    completed_at TIMESTAMPTZ,

    status VARCHAR NOT NULL
        DEFAULT 'RUNNING',

    pipeline_version VARCHAR NOT NULL,

    error_message VARCHAR,

    CHECK (
        status IN (
            'RUNNING',
            'SUCCESS',
            'FAILED',
            'SKIPPED'
        )
    ),

    CHECK (
        completed_at IS NULL
        OR completed_at >= started_at
    )

);


-- One record per source file within an ingestion attempt.

CREATE TABLE IF NOT EXISTS audit.ingestion_file (

    file_id VARCHAR PRIMARY KEY,

    batch_id VARCHAR NOT NULL,

    source_file VARCHAR NOT NULL,

    target_table VARCHAR NOT NULL,

    file_checksum VARCHAR NOT NULL,

    source_records BIGINT,

    inserted_records BIGINT NOT NULL DEFAULT 0,

    unchanged_records BIGINT NOT NULL DEFAULT 0,

    changed_records BIGINT NOT NULL DEFAULT 0,

    duplicate_records BIGINT NOT NULL DEFAULT 0,

    rejected_records BIGINT NOT NULL DEFAULT 0,

    status VARCHAR NOT NULL DEFAULT 'PENDING',

    error_message VARCHAR,

    FOREIGN KEY (batch_id)
        REFERENCES audit.ingestion_batch(batch_id),

    UNIQUE (
        batch_id,
        source_file,
        target_table
    ),

    CHECK (
        status IN (
            'PENDING',
            'SUCCESS',
            'FAILED',
            'SKIPPED'
        )
    ),

    CHECK (source_records >= 0),
    CHECK (inserted_records >= 0),
    CHECK (unchanged_records >= 0),
    CHECK (changed_records >= 0),
    CHECK (duplicate_records >= 0),
    CHECK (rejected_records >= 0)

);


-- One record per executed validation check.

CREATE TABLE IF NOT EXISTS audit.validation_result (

    validation_id VARCHAR PRIMARY KEY,

    batch_id VARCHAR NOT NULL,

    table_name VARCHAR NOT NULL,

    validation_name VARCHAR NOT NULL,

    expected_result VARCHAR,

    observed_result VARCHAR,

    failed_records BIGINT,

    severity VARCHAR NOT NULL,

    status VARCHAR NOT NULL,

    checked_at TIMESTAMPTZ NOT NULL
        DEFAULT CURRENT_TIMESTAMP,

    duration_ms BIGINT,

    FOREIGN KEY (batch_id)
        REFERENCES audit.ingestion_batch(batch_id),

    CHECK (
        severity IN (
            'ERROR',
            'WARNING',
            'INFO'
        )
    ),

    CHECK (
        status IN (
            'PASS',
            'FAIL',
            'WARN',
            'SKIP'
        )
    ),

    CHECK (failed_records >= 0),
    CHECK (duration_ms >= 0)

);