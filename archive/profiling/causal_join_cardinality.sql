-- Measure potential transaction fan-out when joining
-- sales records to promotional data.
--
-- Aggregate both datasets to the shared join grain
-- before calculating the expected join size.

WITH transaction_counts AS (

    SELECT
        TRIM(PRODUCT_ID) AS product_id,
        TRIM(STORE_ID) AS store_id,
        TRIM(WEEK_NO) AS week_no,

        COUNT(*) AS transaction_records

    FROM raw.transaction_data

    GROUP BY 1, 2, 3

),

promotion_counts AS (

    SELECT
        TRIM(PRODUCT_ID) AS product_id,
        TRIM(STORE_ID) AS store_id,
        TRIM(WEEK_NO) AS week_no,

        COUNT(*) AS promotion_records

    FROM raw.causal_data

    GROUP BY 1, 2, 3

),

join_metrics AS (

    SELECT
        t.transaction_records,

        COALESCE(p.promotion_records, 0)
            AS promotion_records

    FROM transaction_counts AS t

    LEFT JOIN promotion_counts AS p
        ON t.product_id = p.product_id
        AND t.store_id = p.store_id
        AND t.week_no = p.week_no

)

SELECT
    SUM(transaction_records)
        AS original_transaction_records,

    SUM(
        CASE
            WHEN promotion_records = 0
                THEN transaction_records
            ELSE 0
        END
    ) AS unmatched_transactions,

    SUM(
        CASE
            WHEN promotion_records > 1
                THEN transaction_records
            ELSE 0
        END
    ) AS transactions_with_multiple_matches,

    SUM(transaction_records * promotion_records)
        AS expected_inner_join_rows,

    SUM(
        transaction_records
        * GREATEST(promotion_records, 1)
    ) AS expected_left_join_rows,

    SUM(
        transaction_records
        * GREATEST(promotion_records - 1, 0)
    ) AS additional_rows_from_fanout,

    ROUND(
        SUM(
            transaction_records
            * GREATEST(promotion_records, 1)
        )
        / NULLIF(SUM(transaction_records), 0),
        6
    ) AS left_join_fanout_factor

FROM join_metrics;