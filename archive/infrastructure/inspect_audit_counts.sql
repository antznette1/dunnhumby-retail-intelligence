-- Verify the initial state of the audit tables.
-- No ingestion attempts have been registered yet.
-- All three tables should contain zero records.

SELECT
    'ingestion_batch' AS table_name,
    COUNT(*) AS record_count
FROM audit.ingestion_batch

UNION ALL

SELECT
    'ingestion_file',
    COUNT(*)
FROM audit.ingestion_file

UNION ALL

SELECT
    'validation_result',
    COUNT(*)
FROM audit.validation_result;