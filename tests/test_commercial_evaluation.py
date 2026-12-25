"""Offline checks for commercial acceptance criteria and provider comparison."""

import json

import pytest

from src.semantic_engine import SemanticEngine
from tests.evaluate_agent import (
    compare_reports,
    describe_failure,
    load_cases,
    missing_expected_values,
    summarise_report,
)


def test_commercial_suite_has_five_unique_cases_and_central_rules():
    cases = load_cases()
    assert len({case["id"] for case in cases}) == len(cases)
    commercial = [case for case in cases if case.get("suite") == "commercial"]
    assert [case["id"] for case in commercial] == [
        "EVAL_014", "EVAL_015", "EVAL_016", "EVAL_017", "EVAL_018",
    ]
    assert all(case["expected_behaviour"] for case in commercial)
    rules = SemanticEngine().get_business_context()["rules"]
    by_id = {rule["id"]: rule["instruction"] for rule in rules}
    assert len(by_id) == len(rules)
    assert "total retailer revenue" in by_id["BR026"]
    assert "at or after" in by_id["BR027"]


def test_rounding_is_allowed_only_for_commercial_summaries():
    case = {"expected_values": [5161901.16, 49.5116521032],
            "allow_rounded_values": True}
    assert missing_expected_values(case, "$5.16M; 49.5%") == []
    assert missing_expected_values(case, "$5.1M; 45.5%") == case["expected_values"]
    exact = {"expected_values": [5161901.16]}
    assert missing_expected_values(exact, "$5.16M") == exact["expected_values"]
    assert missing_expected_values(exact, "$5,161,901.16") == []


def test_dependency_checks_the_primary_measure():
    case = next(c for c in load_cases() if c["id"] == "EVAL_015")
    # All the revenue and growth figures except the requested revenue share.
    incomplete = (
        "Grocery $56,043.66, total $113,192.87, Produce $7,578.92. "
        "Grocery grew 27.28% and Produce 44.04%. Household penetration 93.2%."
    )
    assert missing_expected_values(case, incomplete) == [49.5116521032]
    assert missing_expected_values(case, incomplete + " Grocery share 49.51%.") == []


def test_provider_comparison_is_offline_and_uses_same_cases(tmp_path):
    rows = [
        {"case_id": "EVAL_014", "numerical_pass": True, "latency_seconds": 4,
         "uncached_input_tokens": 1200, "cached_input_tokens": 500,
         "output_tokens": 100,
         "semantic_assessment": {"total_score": 9, "critical_failure": False,
                                 "judge_provider": "openai"}},
        {"case_id": "EVAL_015", "numerical_pass": False, "missing_values": [49.51],
         "latency_seconds": 6, "uncached_input_tokens": 800,
         "cached_input_tokens": 900, "output_tokens": 200,
         "semantic_assessment": {"total_score": 7, "critical_failure": False,
                                 "judge_provider": "openai"}},
    ]
    report = {"provider": "openai", "results": rows}
    summary = summarise_report(report)
    assert summary["deterministic_passes"] == 1
    assert summary["failed_cases"] == ["EVAL_015"]
    assert summary["uncached_input_tokens"] == 2000
    assert summary["cached_input_tokens"] == 1400
    assert summary["output_tokens"] == 300
    assert summary["mean_latency_seconds"] == 5
    assert summary["mean_semantic_score_out_of_10"] == 8

    first, second = tmp_path / "openai.json", tmp_path / "gemini.json"
    first.write_text(json.dumps(report))
    second.write_text(json.dumps({**report, "provider": "gemini"}))
    assert len(compare_reports(first, second)) == 2
    second.write_text(json.dumps({"provider": "gemini", "results": rows[:1]}))
    with pytest.raises(ValueError, match="same evaluation cases"):
        compare_reports(first, second)



def test_nested_provider_failure_is_reported_and_secrets_redacted(monkeypatch):
    monkeypatch.setenv("GOOGLE_API_KEY", "test-secret")
    error = ExceptionGroup("TaskGroup", [
        ExceptionGroup("nested", [
            TimeoutError("Timed out"),
            RuntimeError("provider URL?key=test-secret&status=503"),
        ]),
    ])
    result = describe_failure(error)
    assert result["error_details"] == [
        {"type": "TimeoutError", "message": "Timed out"},
        {"type": "RuntimeError", "message": "provider URL?key=[REDACTED]&status=503"},
    ]
    assert "test-secret" not in json.dumps(result)


def test_incomplete_provider_run_is_not_full_usage_comparison():
    report = {"provider": "gemini", "results": [
        {"case_id": "A", "error": "TaskGroup", "latency_seconds": 90},
        {"case_id": "B", "numerical_pass": True, "latency_seconds": 10,
         "uncached_input_tokens": 200, "cached_input_tokens": 100,
         "total_tokens": 350, "model_calls": 2},
    ]}
    summary = summarise_report(report)
    assert summary["cases"] == 2
    assert summary["completed_cases"] == summary["usage_reported_cases"] == 1
    assert summary["total_tokens"] == 350
    assert summary["mean_latency_seconds"] == 50
