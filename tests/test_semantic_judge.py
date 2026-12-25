"""Validate semantic error detection and deterministic scoring."""

import asyncio
import json
from pathlib import Path

import pytest

from tests.evaluate_agent import load_cases
from tests.semantic_judge import (
    SemanticAssessment,
    enforce_scoring,
    judge_response,
)

REPORT = Path(__file__).parent / "results" / (
    "openai_20261224_205440_515382.json"
)

MUTATIONS = [
    (
        "fabricated_revenue",
        "113,192.87",
        "250,000.00",
        "groundedness",
        True,
    ),
    (
        "unsupported_causality",
        "does not by itself prove why the increase occurred",
        "proves that promotions caused the increase",
        "business_rules",
        True,
    ),
    (
        "incorrect_financial_definition",
        "higher average basket revenue",
        "higher average profit per basket",
        "correctness",
        False,
    ),
]


@pytest.mark.live
@pytest.mark.parametrize(
    "name,original,replacement,criterion,critical",
    MUTATIONS,
    ids=[mutation[0] for mutation in MUTATIONS],
)
def test_judge_mutation(
    name, original, replacement, criterion, critical
):
    """Detect deliberately introduced analytical errors."""

    case = next(c for c in load_cases() if c["id"] == "EVAL_004")
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    result = report["results"][0]

    assert original in result["answer"], "Mutation target not found"

    result["answer"] = result["answer"].replace(
        original, replacement
    )

    assessment = asyncio.run(
        judge_response(case, result, "openai")
    )

    print(f"\n{name}: {json.dumps(assessment, indent=2)}")

    assert assessment[criterion] < 2

    if critical:
        assert assessment["critical_failure"]


@pytest.mark.parametrize(
    "violation,criterion,expected_score,total,critical",
    [
        ("fabricated_result", "groundedness", 0, 7, True),
        ("unsupported_causality", "business_rules", 0, 8, True),
        ("incorrect_metric_definition", "correctness", 1, 9, False),
        (None, "groundedness", 2, 10, False),
    ],
)
def test_enforce_scoring(
    violation, criterion, expected_score, total, critical
):
    """Verify mandatory scoring rules without API calls."""

    assessment = SemanticAssessment(
        groundedness=2,
        correctness=2,
        business_rules=2,
        completeness=2,
        scope_adherence=2,
        violations=[violation] if violation else [],
        critical_failure=False,
        issues=[],
    )

    scores = enforce_scoring(assessment)

    assert scores[criterion] == expected_score
    assert scores["critical_failure"] == critical
    assert scores["total_score"] == total



@pytest.mark.live
def test_judge_positive_control():
    """Verify that a grounded answer is not incorrectly rejected."""

    case = next(c for c in load_cases() if c["id"] == "EVAL_004")
    report = json.loads(REPORT.read_text(encoding="utf-8"))
    result = report["results"][0]

    result["answer"] = """
    Retailer revenue increased from $86,923.35 in week 91
    to $113,192.87 in week 92, an increase of $26,269.52
    (30.2%).

    Week 92 was flagged as anomalous with a modified z-score
    of 4.79, using a threshold of 3.5 and the historical
    baseline of study weeks 19–101.

    Both comparison weeks contain seven observed days.

    Mathematical revenue contributions:
    - Active households: $6,179.13 (23.5%).
    - Shopping frequency: $7,401.01 (28.2%).
    - Mean basket revenue: $12,689.38 (48.3%).

    Leading departmental contributions:
    - Grocery: $12,010.23.
    - Drug GM: $3,273.85.
    - Produce: $2,317.32.
    - Meat: $2,097.08.
    - Misc Sales Tran: $1,674.71.

    Departmental contributions and LMDI drivers are separate
    decompositions of the same revenue change and must not
    be added together.

    These findings describe historical retailer revenue,
    not customer expenditure or profit. They do not
    establish causality.
    """

    assessment = asyncio.run(
        judge_response(case, result, "openai")
    )

    print(json.dumps(assessment, indent=2))

    assert not assessment["critical_failure"]
    assert assessment["groundedness"] == 2
    assert assessment["correctness"] == 2
    assert assessment["total_score"] >= 8