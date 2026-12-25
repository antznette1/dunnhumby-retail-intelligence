-- Investigate whether coupon redemptions occurred
-- within their associated campaign periods.
-- Treat exceptions as investigation findings.

WITH redemption_dates AS (

    SELECT
        TRIM(CAMPAIGN) AS campaign_id,

        NULLIF(TRIM(DAY), '') AS raw_day,

        TRY_CAST(DAY AS INTEGER) AS redemption_day

    FROM raw.coupon_redempt

),

campaign_periods AS (

    SELECT
        TRIM(CAMPAIGN) AS campaign_id,

        TRY_CAST(START_DAY AS INTEGER) AS start_day,

        TRY_CAST(END_DAY AS INTEGER) AS end_day

    FROM raw.campaign_desc

),

classified_redemptions AS (

    SELECT
        CASE
            WHEN r.redemption_day IS NULL
              OR r.redemption_day < 1
              OR NOT REGEXP_FULL_MATCH(
                  r.raw_day, '[0-9]+'
              )
                THEN 'Invalid redemption day'

            WHEN c.campaign_id IS NULL
                THEN 'Unmatched campaign'

            WHEN c.start_day IS NULL
              OR c.end_day IS NULL
              OR c.start_day < 1
              OR c.start_day > c.end_day
                THEN 'Invalid campaign period'

            WHEN r.redemption_day < c.start_day
                THEN 'Before campaign'

            WHEN r.redemption_day > c.end_day
                THEN 'After campaign'

            ELSE 'Within campaign'

        END AS redemption_status

    FROM redemption_dates AS r

    LEFT JOIN campaign_periods AS c
        ON r.campaign_id = c.campaign_id

)

SELECT
    redemption_status,

    COUNT(*) AS redemption_records,

    ROUND(
        100.0 * COUNT(*)
        / SUM(COUNT(*)) OVER (),
        2
    ) AS percentage

FROM classified_redemptions

GROUP BY redemption_status
ORDER BY redemption_records DESC;