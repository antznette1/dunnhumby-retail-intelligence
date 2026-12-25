-- Measure demographic coverage at household level
-- rather than transaction-record level.

WITH transaction_households AS (

    SELECT DISTINCT
        NULLIF(TRIM(household_key), '') AS household_key

    FROM raw.transaction_data

),

demographic_households AS (

    SELECT
        NULLIF(TRIM(household_key), '') AS household_key

    FROM raw.hh_demographic

),

coverage_metrics AS (

    SELECT
        COUNT(*) AS total_households,

        COUNT(*) FILTER (
            WHERE d.household_key IS NOT NULL
        ) AS households_with_demographics,

        COUNT(*) FILTER (
            WHERE d.household_key IS NULL
        ) AS households_without_demographics

    FROM transaction_households AS t

    LEFT JOIN demographic_households AS d
        ON t.household_key = d.household_key

    WHERE t.household_key IS NOT NULL

)

SELECT
    total_households,
    households_with_demographics,
    households_without_demographics,

    ROUND(
        100.0 * households_with_demographics
        / NULLIF(total_households, 0),
        2
    ) AS household_coverage_pct

FROM coverage_metrics;