-- Profile temporal attributes before assigning
-- their final staging data types.

WITH normalised_values AS (

    SELECT
        NULLIF(TRIM(DAY), '') AS day_value,
        NULLIF(TRIM(WEEK_NO), '') AS week_value,
        NULLIF(TRIM(TRANS_TIME), '') AS time_value

    FROM raw.transaction_data

),

typed_values AS (

    SELECT
        day_value,
        week_value,
        time_value,

        TRY_CAST(day_value AS INTEGER) AS day_number,
        TRY_CAST(week_value AS INTEGER) AS week_number

    FROM normalised_values

)

SELECT
    COUNT(*) AS total_records,

    -- Day profiling.
    COUNT(*) FILTER (
        WHERE day_value IS NULL
    ) AS missing_days,

    COUNT(*) FILTER (
        WHERE day_value IS NOT NULL
          AND NOT REGEXP_FULL_MATCH(day_value, '[0-9]+')
    ) AS invalid_day_format,

    COUNT(*) FILTER (
        WHERE day_value IS NOT NULL
          AND day_number IS NULL
    ) AS invalid_day_conversion,

    MIN(day_number) AS min_day,
    MAX(day_number) AS max_day,
    COUNT(DISTINCT day_number) AS distinct_days,

    -- Week profiling.
    COUNT(*) FILTER (
        WHERE week_value IS NULL
    ) AS missing_weeks,

    COUNT(*) FILTER (
        WHERE week_value IS NOT NULL
          AND NOT REGEXP_FULL_MATCH(week_value, '[0-9]+')
    ) AS invalid_week_format,

    COUNT(*) FILTER (
        WHERE week_value IS NOT NULL
          AND week_number IS NULL
    ) AS invalid_week_conversion,

    MIN(week_number) AS min_week,
    MAX(week_number) AS max_week,
    COUNT(DISTINCT week_number) AS distinct_weeks,

    -- Transaction time profiling.
    COUNT(*) FILTER (
        WHERE time_value IS NULL
    ) AS missing_times,

    MIN(LENGTH(time_value)) AS min_time_length,
    MAX(LENGTH(time_value)) AS max_time_length,

    COUNT(*) FILTER (
        WHERE time_value IS NOT NULL
          AND NOT REGEXP_FULL_MATCH(time_value, '[0-9]{1,4}')
    ) AS non_numeric_time_format

FROM typed_values;