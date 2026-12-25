-- Validate that each study day belongs
-- to exactly one study week.

WITH day_mapping AS (

    SELECT
        CAST(DAY AS INTEGER) AS day_number,

        COUNT(
            DISTINCT CAST(WEEK_NO AS INTEGER)
        ) AS distinct_weeks

    FROM raw.transaction_data

    GROUP BY day_number

)

SELECT
    COUNT(*) AS total_days,

    COUNT(*) FILTER (
        WHERE distinct_weeks = 1
    ) AS days_with_one_week,

    COUNT(*) FILTER (
        WHERE distinct_weeks > 1
    ) AS days_with_multiple_weeks,

    MAX(distinct_weeks) AS max_weeks_per_day

FROM day_mapping;