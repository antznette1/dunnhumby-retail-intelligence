"""Regression tests for governed queries and the Grocery scope failure."""

from decimal import Decimal

import duckdb
import pytest

from src.semantic_engine import SemanticEngine


@pytest.fixture
def engine(tmp_path):
    """Small independent warehouse with overlapping baskets and mixed labels."""
    db = tmp_path / "test.duckdb"
    with duckdb.connect(str(db)) as conn:
        conn.execute("""
            CREATE SCHEMA mart;
            CREATE TABLE mart.dim_product (
                product_id INTEGER, department VARCHAR, brand VARCHAR,
                commodity_desc VARCHAR, sub_commodity_desc VARCHAR
            );
            INSERT INTO mart.dim_product VALUES
              (1, 'GROCERY', 'Private', 'CEREAL', 'OATS'),
              (2, 'GROCERY', 'National', 'BREAD', 'ROLLS'),
              (3, 'PRODUCE', 'National', 'FRUIT', 'APPLE');
            CREATE TABLE mart.fact_transaction (
                study_week INTEGER, study_day INTEGER, household_key INTEGER,
                basket_id INTEGER, store_id INTEGER, product_id INTEGER,
                sales_value DECIMAL(12,2)
            );
            INSERT INTO mart.fact_transaction VALUES
              (91, 636, 1, 10, 1, 1, 10.00),
              (91, 636, 1, 10, 1, 3, 12.00),
              (92, 643, 1, 11, 1, 1, 20.00),
              (92, 643, 1, 11, 1, 2, 10.00),
              (92, 644, 2, 12, 1, 2, 15.00),
              (92, 644, 2, 12, 1, 3, 50.00);
        """)
    return SemanticEngine(database_path=db)


@pytest.mark.parametrize("department", ["GROCERY", "Grocery", "grocery", " grocery "])
def test_category_scope(engine, department):
    segment = {"department": department}
    result = engine.execute_metric("retailer_revenue", {"study_week": 92}, segment)
    assert result["value"] == Decimal("45.00")
    assert result["segment"] == {"department": "GROCERY"}
    assert engine.execute_metric("active_households", {"study_week": 92}, segment)["value"] == 2
    assert engine.execute_metric("total_baskets", {"study_week": 92}, segment)["value"] == 2
    assert engine.execute_metric("average_basket_revenue", {"study_week": 92}, segment)["value"] == pytest.approx(22.5)


def test_categories_list_and_brand(engine):
    assert engine.execute_metric("retailer_revenue", segment={
        "department": ["grocery", "Produce"]
    })["value"] == Decimal("117.00")
    assert engine.execute_metric("retailer_revenue", segment={
        "department": "Grocery", "brand": "Private"
    })["value"] == Decimal("30.00")


def test_unknown_category_is_not_zero(engine):
    with pytest.raises(ValueError, match="Unknown department"):
        engine.execute_metric("retailer_revenue", segment={"department": "NOT A DEPARTMENT"})


def test_known_category_without_transactions(engine):
    assert engine.execute_metric("retailer_revenue", {"study_week": 90},
                                 {"department": "Grocery"})["value"] is None
    assert engine.execute_metric("total_baskets", {"study_week": 90},
                                 {"department": "Grocery"})["value"] == 0


def test_filter_and_sql_injection_are_rejected(engine):
    with pytest.raises(ValueError, match="Unsupported filter"):
        engine.execute_metric("retailer_revenue", {"department": "Grocery"})
    with pytest.raises(ValueError, match="Unknown department"):
        engine.execute_metric("retailer_revenue", segment={
            "department": "GROCERY' OR 1=1 --"
        })
    sql, params = engine.compile_metric("retailer_revenue", {"study_week": 92},
                                        {"department": "grocery"})
    assert "GROCERY" not in sql
    assert params == [92, "GROCERY"]


def test_nonadditive_basket_penetration(engine):
    result = engine.execute_metric("basket_penetration", {"study_week": 92},
                                   {"department": "Grocery"})
    assert result["value"] == pytest.approx(100.0)


def test_segmented_product_count(engine):
    assert engine.execute_metric("distinct_products_purchased", {"study_week": 92},
                                 {"department": "Grocery"})["value"] == 2


def test_unsupported_metric(engine):
    with pytest.raises(ValueError, match="Unsupported metric"):
        engine.execute_metric("profit")


@pytest.mark.warehouse
def test_actual_grocery_and_overall_baselines():
    engine = SemanticEngine()
    assert engine.execute_metric("retailer_revenue")["value"] == Decimal("8057463.08")
    for label in ("Grocery", "GROCERY", "grocery"):
        assert engine.execute_metric("retailer_revenue", {"study_week": 92},
                                     {"department": label})["value"] == Decimal("56043.66")
    full = engine.execute_metric("retailer_revenue", segment={"department": "Grocery"})
    assert full["value"] == engine.execute_metric(
        "retailer_revenue", segment={"department": "GROCERY"}
    )["value"]
    assert full["value"] == Decimal("4093814.14")
    names = ["retailer_revenue", "active_households", "total_baskets", "average_basket_revenue"]
    result = engine.execute_metrics(names, segment={"department": "grocery"})
    assert [float(row["value"]) for row in result] == pytest.approx(
        [4093814.14, 2500, 215411, 19.00466614982522]
    )


def test_tool_boundary_corrects_misplaced_category(engine, monkeypatch):
    from src import mcp_server

    monkeypatch.setattr(mcp_server, "engine", engine)
    result = mcp_server.show_kpis(
        filters={"study_week": 92, "department": "Grocery"},
        baseline_filters={"study_week": 91, "department": "GROCERY"},
    )
    assert result["filters"] == {"study_week": 92}
    assert result["baseline_filters"] == {"study_week": 91}
    assert result["segment"] == {"department": "GROCERY"}
    assert result["metrics"][0]["value"] == "45.00"
    assert result["metrics"][4]["value"] == "10.00"

    with pytest.raises(ValueError, match="Conflicting restrictions"):
        mcp_server.show_kpis(
            filters={"study_week": 92, "department": "Produce"},
            segment={"department": "Grocery"},
        )


def test_core_metrics_share_one_sql_query(engine):
    names = ["retailer_revenue", "active_households", "total_baskets", "average_basket_revenue"]
    compiled = engine.compile_metrics(names, {"study_week": 92}, {"department": "Grocery"})
    assert len(compiled) == 1
    assert compiled[0]["metric_ids"] == names
    batch = engine.execute_metrics(names, {"study_week": 92}, {"department": "grocery"})
    separate = [engine.execute_metric(name, {"study_week": 92}, {"department": "GROCERY"}) for name in names]
    assert [row["value"] for row in batch] == [row["value"] for row in separate]
    assert [row["value"] for row in batch] == [Decimal("45.00"), 2, 2, 22.5]


def test_preaggregations_and_contextual_ratios_keep_separate_grain(engine):
    names = ["retailer_revenue", "median_basket_revenue", "basket_penetration", "total_baskets"]
    plans = engine.compile_metrics(names, {"study_week": 92}, {"department": "Grocery"})
    assert len(plans) == 3
    batch = engine.execute_metrics(names, {"study_week": 92}, {"department": "Grocery"})
    single = [engine.execute_metric(name, {"study_week": 92}, {"department": "Grocery"}) for name in names]
    assert [row["metric_id"] for row in batch] == names
    assert [row["value"] for row in batch] == [row["value"] for row in single]
