-- Profile promotional display and mailer codes.
-- Identify observed categories and missing values.
-- Calculate frequency and percentage distributions.

WITH promotion_values AS (

    SELECT
        NULLIF(TRIM(display), '') AS display,
        NULLIF(TRIM(mailer), '') AS mailer

    FROM raw.causal_data

),

code_counts AS (

    SELECT
        'display' AS attribute,
        display AS code,
        COUNT(*) AS record_count

    FROM promotion_values
    GROUP BY display

    UNION ALL

    SELECT
        'mailer' AS attribute,
        mailer AS code,
        COUNT(*) AS record_count

    FROM promotion_values
    GROUP BY mailer

)

SELECT
    attribute,
    code,
    record_count,

    ROUND(
        100.0 * record_count
        / SUM(record_count) OVER (
            PARTITION BY attribute
        ),
        4
    ) AS percentage

FROM code_counts

ORDER BY
    attribute,
    record_count DESC;