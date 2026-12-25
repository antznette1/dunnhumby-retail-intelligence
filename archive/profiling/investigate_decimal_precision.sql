-- Investigate source values reported as having
-- more than two significant decimal places.

WITH financial_values AS (

    SELECT
        TRIM(SALES_VALUE) AS sales_value,
        TRIM(RETAIL_DISC) AS retail_disc

    FROM raw.transaction_data

),

long_format AS (

    SELECT
        column_name,
        raw_value

    FROM financial_values

    UNPIVOT (
        raw_value FOR column_name IN (
            sales_value,
            retail_disc
        )
    )

),

precision_check AS (

    SELECT
        column_name,
        raw_value,

        LENGTH(
            RTRIM(SPLIT_PART(raw_value, '.', 2), '0')
        ) AS reported_decimal_places,

        TRY_CAST(raw_value AS DECIMAL(38, 12))
            AS converted_value,

        TRY_CAST(raw_value AS DECIMAL(18, 2))
            AS rounded_value

    FROM long_format

)

SELECT DISTINCT
    column_name,
    raw_value,
    reported_decimal_places,
    converted_value,
    rounded_value

FROM precision_check

WHERE reported_decimal_places > 2

ORDER BY
    reported_decimal_places DESC,
    column_name,
    raw_value

LIMIT 30;