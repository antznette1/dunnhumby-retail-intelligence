-- Identify campaigns that are not fully covered
-- by the transaction observation window.

WITH study_window AS (

    SELECT
        MIN(CAST(DAY AS INTEGER)) AS first_day,
        MAX(CAST(DAY AS INTEGER)) AS last_day

    FROM raw.transaction_data

),

campaigns AS (

    SELECT
        CAMPAIGN AS campaign_id,
        DESCRIPTION AS campaign_type,
        CAST(START_DAY AS INTEGER) AS start_day,
        CAST(END_DAY AS INTEGER) AS end_day

    FROM raw.campaign_desc

),

coverage AS (

    SELECT
        campaign_id,
        campaign_type,
        start_day,
        end_day,

        end_day - start_day + 1
            AS campaign_duration,

        GREATEST(
            LEAST(end_day, last_day)
            - GREATEST(start_day, first_day) + 1,
            0
        ) AS observed_days

    FROM campaigns
    CROSS JOIN study_window

)

SELECT
    campaign_id,
    campaign_type,
    start_day,
    end_day,
    campaign_duration,
    observed_days,

    campaign_duration - observed_days
        AS unobserved_days,

    ROUND(
        100.0 * observed_days
        / NULLIF(campaign_duration, 0),
        2
    ) AS coverage_pct

FROM coverage

WHERE observed_days < campaign_duration;