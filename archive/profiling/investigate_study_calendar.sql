-- Investigate the actual relationship between
-- study days and study weeks.

WITH day_week_mapping AS (

    SELECT DISTINCT
        CAST(DAY AS INTEGER) AS day_number,
        CAST(WEEK_NO AS INTEGER) AS week_number

    FROM raw.transaction_data

)

SELECT
    week_number,

    MIN(day_number) AS first_day,

    MAX(day_number) AS last_day,

    COUNT(DISTINCT day_number) AS days_in_week,

    MAX(day_number) - MIN(day_number) + 1
        AS expected_contiguous_days

FROM day_week_mapping

GROUP BY week_number
ORDER BY week_number;