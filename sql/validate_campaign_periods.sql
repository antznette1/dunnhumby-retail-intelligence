-- Validate campaign start and end days.
-- Identify invalid periods and periods extending
-- beyond the observed transaction window.

WITH study_window AS (

    SELECT
        MIN(CAST(DAY AS INTEGER)) AS first_study_day,
        MAX(CAST(DAY AS INTEGER)) AS last_study_day

    FROM raw.transaction_data

),

campaign_periods AS (

    SELECT
        CAMPAIGN AS campaign_id,

        NULLIF(TRIM(START_DAY), '') AS raw_start_day,
        NULLIF(TRIM(END_DAY), '') AS raw_end_day,

        TRY_CAST(START_DAY AS INTEGER) AS start_day,
        TRY_CAST(END_DAY AS INTEGER) AS end_day

    FROM raw.campaign_desc

)

SELECT
    COUNT(*) AS total_campaigns,

    COUNT(*) FILTER (
        WHERE start_day IS NULL
           OR end_day IS NULL
           OR NOT REGEXP_FULL_MATCH(
               raw_start_day, '[0-9]+'
           )
           OR NOT REGEXP_FULL_MATCH(
               raw_end_day, '[0-9]+'
           )
           OR start_day < 1
           OR end_day < 1
    ) AS invalid_campaign_days,

    COUNT(*) FILTER (
        WHERE start_day > end_day
    ) AS invalid_periods,

    MIN(start_day) AS earliest_campaign_start,

    MAX(end_day) AS latest_campaign_end,

    MIN(end_day - start_day + 1)
        AS shortest_campaign_days,

    MAX(end_day - start_day + 1)
        AS longest_campaign_days,

    COUNT(*) FILTER (
        WHERE start_day < first_study_day
           OR end_day > last_study_day
    ) AS campaigns_outside_study_window

FROM campaign_periods

CROSS JOIN study_window;