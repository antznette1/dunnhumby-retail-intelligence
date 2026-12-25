-- Assess the impact of rounding financial values.
-- Compare original precision with two and four
-- decimal-place representations.

WITH financial_values AS (

    SELECT
        CAST(SALES_VALUE AS DECIMAL(38, 12))
            AS sales_value,

        CAST(RETAIL_DISC AS DECIMAL(38, 12))
            AS retail_disc

    FROM raw.transaction_data

),

long_format AS (

    SELECT
        column_name,
        original_value

    FROM financial_values

    UNPIVOT (
        original_value FOR column_name IN (
            sales_value,
            retail_disc
        )
    )

)

SELECT
    column_name,

    COUNT(*) AS total_records,

    MIN(original_value) AS min_value,

    MAX(original_value) AS max_value,

    COUNT(*) FILTER (
        WHERE original_value <> ROUND(original_value, 2)
    ) AS changed_at_2dp,

    COUNT(*) FILTER (
        WHERE original_value <> ROUND(original_value, 4)
    ) AS changed_at_4dp,

    SUM(original_value) AS original_total,

    SUM(ROUND(original_value, 2)) AS rounded_total_2dp,

    SUM(ROUND(original_value, 4)) AS rounded_total_4dp,

    SUM(ROUND(original_value, 2) - original_value)
        AS net_rounding_difference_2dp,

    SUM(ROUND(original_value, 4) - original_value)
        AS net_rounding_difference_4dp,

    SUM(ABS(ROUND(original_value, 2) - original_value))
        AS absolute_rounding_difference_2dp,

    MAX(ABS(ROUND(original_value, 2) - original_value))
        AS max_rounding_difference_2dp

FROM long_format

GROUP BY column_name
ORDER BY column_name;