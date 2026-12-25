-- Profile numerical transaction attributes.
-- Investigate missing values, ranges, signs and precision.
-- Preserve the original raw data.

WITH normalised_values AS (

    SELECT
        NULLIF(TRIM(QUANTITY), '') AS quantity,
        NULLIF(TRIM(SALES_VALUE), '') AS sales_value,
        NULLIF(TRIM(RETAIL_DISC), '') AS retail_disc,
        NULLIF(TRIM(COUPON_DISC), '') AS coupon_disc,
        NULLIF(TRIM(COUPON_MATCH_DISC), '') AS coupon_match_disc

    FROM raw.transaction_data

),

long_format AS (

    SELECT
        column_name,
        raw_value

    FROM normalised_values

    UNPIVOT INCLUDE NULLS (
        raw_value FOR column_name IN (
            quantity,
            sales_value,
            retail_disc,
            coupon_disc,
            coupon_match_disc
        )
    )

),

typed_values AS (

    SELECT
        column_name,
        raw_value,
        TRY_CAST(raw_value AS DECIMAL(38, 12))
            AS numeric_value

    FROM long_format

)

SELECT
    column_name,

    COUNT(*) AS total_records,

    COUNT(*) FILTER (
        WHERE raw_value IS NULL
    ) AS missing_values,

    COUNT(*) FILTER (
        WHERE raw_value IS NOT NULL
          AND numeric_value IS NULL
    ) AS invalid_values,

    MIN(numeric_value) AS min_value,

    MAX(numeric_value) AS max_value,

    ROUND(AVG(numeric_value), 4) AS mean_value,

    COUNT(*) FILTER (
        WHERE numeric_value < 0
    ) AS negative_values,

    COUNT(*) FILTER (
        WHERE numeric_value = 0
    ) AS zero_values,

    COUNT(*) FILTER (
        WHERE numeric_value > 0
    ) AS positive_values,

    COUNT(*) FILTER (
        WHERE numeric_value <> TRUNC(numeric_value)
    ) AS fractional_values,

    MAX(
        LENGTH(
            RTRIM(SPLIT_PART(raw_value, '.', 2), '0')
        )
    ) AS max_decimal_places

FROM typed_values

GROUP BY column_name
ORDER BY column_name;