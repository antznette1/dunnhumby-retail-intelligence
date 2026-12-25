-- Inspect database-enforced audit constraints.
-- Confirm that primary keys, foreign keys,
-- uniqueness and check constraints exist.

SELECT
    table_name,
    constraint_type,
    constraint_text

FROM duckdb_constraints()

WHERE schema_name = 'audit'

ORDER BY
    table_name,
    constraint_type,
    constraint_text;