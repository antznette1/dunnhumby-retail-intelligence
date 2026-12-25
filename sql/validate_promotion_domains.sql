-- Validate promotional codes against the official
-- Dunnhumby Complete Journey User Guide (2023).
-- Reference: Page 6, causal_data.

WITH promotion_values AS (

    SELECT
        NULLIF(TRIM(display), '') AS display_code,
        NULLIF(TRIM(mailer), '') AS mailer_code

    FROM raw.causal_data

)

SELECT
    COUNT(*) AS total_records,

    COUNT(*) FILTER (
        WHERE display_code IS NULL
    ) AS missing_display_codes,

    COUNT(*) FILTER (
        WHERE display_code NOT IN (
            '0', '1', '2', '3', '4',
            '5', '6', '7', '9', 'A'
        )
    ) AS invalid_display_codes,

    COUNT(*) FILTER (
        WHERE mailer_code IS NULL
    ) AS missing_mailer_codes,

    COUNT(*) FILTER (
        WHERE mailer_code NOT IN (
            '0', 'A', 'C', 'D', 'F', 'H',
            'J', 'L', 'P', 'X', 'Z'
        )
    ) AS invalid_mailer_codes

FROM promotion_values;