"""Validate revenue diagnostics against established EDA results."""

import pytest

from src.revenue_diagnostics import (
    get_weekly_metrics,
    detect_revenue_anomalies,
    decompose_revenue_change,
    analyse_department_contributions,
)


@pytest.mark.warehouse
def test_weekly_metrics():
    weekly = get_weekly_metrics(91, 92)

    assert weekly["study_week"].tolist() == [91, 92]
    assert weekly["revenue"].tolist() == pytest.approx(
        [86923.35, 113192.87], abs=0.01, rel=0
    )
    assert weekly["active_households"].tolist() == [1342, 1428]
    assert weekly["baskets"].tolist() == [2933, 3362]
    assert not weekly["is_partial_week"].any()


@pytest.mark.warehouse
def test_revenue_anomalies():
    result = detect_revenue_anomalies()

    assert result["median_revenue"] == pytest.approx(86810.11)
    assert result["mad"] == pytest.approx(3716.29)
    assert len(result["anomalies"]) == 1

    anomaly = result["anomalies"][0]
    assert anomaly["study_week"] == 92
    assert anomaly["modified_z_score"] == pytest.approx(4.78835)


@pytest.mark.warehouse
def test_revenue_decomposition():
    result = decompose_revenue_change(91, 92)

    assert result["revenue_change"] == pytest.approx(26269.52)
    assert result["growth_pct"] == pytest.approx(30.22148)

    assert result["contributions"] == pytest.approx({
        "active_households": 6179.13,
        "shopping_frequency": 7401.01,
        "mean_basket_revenue": 12689.38,
    }, abs=0.01, rel=0)

    assert abs(result["residual"]) <= 0.01


@pytest.mark.warehouse
def test_department_contributions():
    result = analyse_department_contributions(91, 92)
    departments = result["departments"]

    assert result["baseline_revenue"] == pytest.approx(86923.35)
    assert result["target_revenue"] == pytest.approx(113192.87)
    assert result["growth_pct"] == pytest.approx(30.22148)
    assert result["baseline_metrics"]["active_households"] == 1342
    assert result["target_metrics"]["baskets"] == 3362
    assert result["target_metrics"]["average_basket_revenue"] == pytest.approx(113192.87 / 3362)
    assert departments[0]["department"] == "GROCERY"
    assert departments[0]["revenue_change"] == pytest.approx(12010.23)

    assert sum(d["revenue_change"] for d in departments) == pytest.approx(
        26269.52, abs=0.01, rel=0
    )


@pytest.mark.warehouse
def test_limited_department_contributions_reconcile():
    result = analyse_department_contributions(91, 92, limit=5)
    assert len(result["departments"]) == 5
    assert result["total_departments"] > 5
    assert result["departments"][0]["department"] == "GROCERY"
    assert sum(row["revenue_change"] for row in result["departments"]) + (
        result["omitted_revenue_change"]
    ) == pytest.approx(result["revenue_change"], abs=0.01, rel=0)


@pytest.mark.parametrize("tool", [
    decompose_revenue_change,
    analyse_department_contributions,
])
@pytest.mark.parametrize("start, end", [
    (0, 92),
    (92, 91),
    (92, 92),
    (1, 92),
    (91, 102),
])
def test_invalid_comparisons(tool, start, end):
    """Reject invalid, reversed and incomplete comparison periods."""

    with pytest.raises(ValueError):
        tool(start, end)


@pytest.mark.parametrize("threshold", [0, -1, float("nan")])
def test_invalid_threshold(threshold):
    with pytest.raises(ValueError):
        detect_revenue_anomalies(threshold)


@pytest.mark.warehouse
def test_revenue_decline():
    """Negative revenue movements must also reconcile."""

    result = decompose_revenue_change(92, 93)

    assert result["revenue_change"] < 0
    assert abs(result["residual"]) <= 0.01