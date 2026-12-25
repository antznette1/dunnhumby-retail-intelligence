-- Investigate repeated product-store-week combinations.
-- Distinguish redundant records from conflicting attributes.

WITH key_groups AS (

    SELECT
        TRIM(PRODUCT_ID) AS product_id,
        TRIM(STORE_ID) AS store_id,
        TRIM(WEEK_NO) AS week_no,

        COUNT(*) AS occurrence_count,

        COUNT(DISTINCT (
            display,
            mailer
        )) AS attribute_variants

    FROM raw.causal_data

    GROUP BY
        TRIM(PRODUCT_ID),
        TRIM(STORE_ID),
        TRIM(WEEK_NO)

    HAVING COUNT(*) > 1

)

SELECT
    COUNT(*) AS repeated_keys,

    SUM(occurrence_count) AS records_in_repeated_groups,

    SUM(occurrence_count - 1) AS excess_key_records,

    SUM(occurrence_count - attribute_variants)
        AS redundant_attribute_records,

    COUNT(*) FILTER (
        WHERE attribute_variants = 1
    ) AS keys_with_identical_attributes,

    COUNT(*) FILTER (
        WHERE attribute_variants > 1
    ) AS keys_with_conflicting_attributes,

    SUM(attribute_variants - 1)
        AS additional_attribute_variants

FROM key_groups;