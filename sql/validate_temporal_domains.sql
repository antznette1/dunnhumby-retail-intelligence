-- Validate temporal business rules.
-- Test HHMM time ranges and day-week consistency.

WITH temporal_values AS (

    SELECT
        TRY_CAST(TRIM(DAY) AS INTEGER)
            AS day_number,

        TRY_CAST(TRIM(WEEK_NO) AS INTEGER)
            AS week_number,

        TRIM(TRANS_TIME) AS transaction_time

    FROM raw.transaction_data

),

parsed_values AS (

    SELECT
        day_number,
        week_number,
        transaction_time,

        -- Extract the first two characters as hours.
        TRY_CAST(
            SUBSTRING(transaction_time, 1, 2)
            AS INTEGER
        ) AS hour_number,

        -- Extract the final two characters as minutes.
        TRY_CAST(
            SUBSTRING(transaction_time, 3, 2)
            AS INTEGER
        ) AS minute_number,

        -- Calculate the expected study week.
        -- The first observed study week contains five days.
-- Apply a two-day offset to the weekly calculation.
((day_number + 1) // 7) + 1
    AS expected_week
       

    FROM temporal_values

)

SELECT
    COUNT(*) AS total_records,

    COUNT(*) FILTER (
        WHERE day_number IS NULL
           OR day_number < 1
    ) AS invalid_days,

    COUNT(*) FILTER (
        WHERE week_number IS NULL
           OR week_number < 1
    ) AS invalid_weeks,

    COUNT(*) FILTER (
        WHERE day_number IS NOT NULL
          AND week_number IS NOT NULL
          AND week_number <> expected_week
    ) AS day_week_mismatches,

    COUNT(*) FILTER (
        WHERE transaction_time IS NULL
           OR NOT REGEXP_FULL_MATCH(
               transaction_time, '[0-9]{4}'
           )
           OR hour_number IS NULL
           OR minute_number IS NULL
           OR hour_number NOT BETWEEN 0 AND 23
           OR minute_number NOT BETWEEN 0 AND 59
    ) AS invalid_times,

    COUNT(*) FILTER (
        WHERE transaction_time = '2400'
    ) AS midnight_2400_records,

    MIN(transaction_time) AS earliest_time,

    MAX(transaction_time) AS latest_time

FROM parsed_values;