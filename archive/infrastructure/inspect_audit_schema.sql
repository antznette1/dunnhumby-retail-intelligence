-- Inspect the physical structure of our audit tables.
-- Verify column names, data types, nullability
-- and default values against the audit design.

SELECT
    table_name,
    ordinal_position,
    column_name,
    data_type,
    is_nullable,
    column_default

FROM information_schema.columns

WHERE table_schema = 'audit'

ORDER BY
    table_name,
    ordinal_position;