"""No-API tests of response contracts using invented evidence, not eval values."""

import pytest

from src.response_validation import InvestigationResponse, validate_response


def segment_evidence():
    return {
        "E1": {
            "call_id": "real-segment-call", "tool": "analyse_customer_segments",
            "requirements": ["Customer value", "Customer behaviour"],
            "evidence_status": "verified",
            "payload": {
                "start_week": 10, "end_week": 25, "eligible_households": 100,
                # The leading segment deliberately appears second.
                "segments": [
                    {"segment": "Small group", "total_revenue": 1500,
                     "revenue_pct": 15, "households": 75, "household_pct": 75},
                    {"segment": "Leading group", "total_revenue": "8500.25",
                     "revenue_pct": 85, "households": 25, "household_pct": 25},
                ],
            },
        },
        "E2": {
            "call_id": "real-anomaly-call", "tool": "detect_revenue_anomalies",
            "requirements": ["Anomaly"], "evidence_status": "verified",
            "payload": {"anomalies": []},
        },
    }


def finding(label, source="E1", segments=None, text="Interpretation.", status="answered"):
    return {
        "requirement": label, "status": status, "text": text,
        "evidence": [{"source": source, "segments": segments or []}],
    }


def test_governed_segment_value_is_rendered_without_model_repeating_it():
    response = InvestigationResponse(findings=[
        finding("Customer value", segments=["@highest_revenue"]),
        finding("Customer behaviour", segments=["Leading group"]),
    ])
    answer, review = validate_response(["Customer value", "Customer behaviour"],
                                       response, segment_evidence())
    assert review["structural_status"] == "passed"
    assert review["semantic_completeness"] == "not_assessed"
    assert answer.count("$8,500.25") == 1
    assert "85.00% of eligible-household revenue" in answer
    assert "25 households (25.00%" in answer
    assert "study weeks 10–25; 100 eligible households" in answer
    assert "Households first observed at or after week 10 are excluded." in answer
    assert "$1,500.00" not in answer
    assert all(row["evidence_references"][0]["call_id"] == "real-segment-call"
               for row in review["requirements"])


def test_named_segment_is_respected_instead_of_defaulting_to_leader():
    response = InvestigationResponse(findings=[
        finding("Customer value", segments=["Small group"]),
    ])
    answer, review = validate_response(["Customer value"], response, segment_evidence())
    assert review["structural_status"] == "passed"
    assert "$1,500.00" in answer and "$8,500.25" not in answer


@pytest.mark.parametrize("item", [
    finding("Customer value", source="not-a-real-reference"),
    finding("Customer value", source="E2"),
    finding("Customer value", segments=["Leading group"], text=""),
])
def test_bad_reference_selection_or_empty_text_is_not_published(item):
    response = InvestigationResponse(findings=[item])
    answer, review = validate_response(["Customer value"], response, segment_evidence())
    assert review["structural_status"] == "failed"
    assert review["issues"]
    assert "could not validate" in answer
    assert "Interpretation." not in answer


def test_missing_duplicate_and_unknown_requirements_are_visible():
    response = InvestigationResponse(findings=[
        finding("Customer value", segments=["Leading group"]),
        finding("Customer value", segments=["Leading group"]),
        finding("Invented requirement", source="E2"),
    ])
    answer, review = validate_response(["Customer value", "Anomaly"], response, segment_evidence())
    assert review["structural_status"] == "failed"
    assert any("Duplicate findings" in issue for issue in review["issues"])
    assert any("Missing finding" in issue for issue in review["issues"])
    assert any("Undeclared requirement" in issue for issue in review["issues"])
    # Invalid model findings remain rejected. Independently verified data
    # is still displayed as evidence, not as an accepted finding.
    assert "Interpretation." not in answer
    assert "**Verified customer segment profile**" in answer
    assert "$8,500.25" in answer


def test_missing_required_result_field_does_not_invent_value():
    evidence = segment_evidence()
    del evidence["E1"]["payload"]["segments"][1]["total_revenue"]
    response = InvestigationResponse(findings=[
        finding("Customer value", segments=["Leading group"]),
    ])
    answer, review = validate_response(["Customer value"], response, evidence)
    assert review["structural_status"] == "failed"
    assert "could not validate" in answer


def test_unsupported_is_an_explicit_valid_response_not_verified_attribution():
    evidence = segment_evidence()
    evidence["E2"]["evidence_status"] = "failed"
    response = InvestigationResponse(findings=[
        finding("Anomaly", source="E2", status="unsupported", text="The evidence could not be retrieved."),
    ])
    answer, review = validate_response(["Anomaly"], response, evidence)
    assert review["structural_status"] == "passed"
    assert review["requirements"][0]["declared_answer_status"] == "unsupported"
    assert review["requirements"][0]["semantic_sufficiency"] == "not_assessed"
    assert "Evidence insufficient." in answer


def test_success_claim_without_usable_results_is_rejected():
    evidence = segment_evidence()
    evidence["E2"]["evidence_status"] = "failed"
    response = InvestigationResponse(findings=[finding("Anomaly", source="E2")])
    _, review = validate_response(["Anomaly"], response, evidence)
    assert review["structural_status"] == "failed"


def test_unparseable_synthesis_does_not_trigger_unbounded_retry():
    answer, review = validate_response(["Customer value", "Anomaly"], None, segment_evidence())
    assert review["structural_status"] == "failed"
    assert len(review["requirements"]) == 2
    assert answer.count("could not validate") == 2
    assert "Structured synthesis could not be parsed." in review["issues"]


@pytest.mark.parametrize("selection", [[], ["Unresolvable display label"], ["@highest_revenue", "Unknown"]])
def test_optional_selection_falls_back_to_verified_profile(selection):
    response = InvestigationResponse(findings=[
        finding("Customer value", segments=selection),
    ])
    answer, review = validate_response(["Customer value"], response, segment_evidence())
    assert review["structural_status"] == "passed"
    assert "$8,500.25" in answer and "$1,500.00" in answer
    record = review["requirements"][0]["evidence_references"][0]
    assert record["segment_selection"]["selection_mode"] == "full_profile"
    assert review["requirements"][0]["notices"]
    assert "Interpretation." in answer


def test_selection_matches_case_and_outer_whitespace_without_guessing():
    response = InvestigationResponse(findings=[
        finding("Customer value", segments=[" leading GROUP "]),
    ])
    answer, review = validate_response(["Customer value"], response, segment_evidence())
    assert review["structural_status"] == "passed"
    assert "$8,500.25" in answer and "$1,500.00" not in answer


def test_current_investigation_can_cite_supplemental_evidence():
    evidence = {
        "E1": {"call_id": "department", "tool": "calculate_metric",
               "requirements": ["Dependency"], "evidence_status": "verified",
               "payload": {"value": 10}},
        "E2": {"call_id": "total", "tool": "analyse_department_contributions",
               "requirements": ["Comparison"], "evidence_status": "verified",
               "payload": {"target_revenue": 20}},
    }
    response = InvestigationResponse(findings=[
        {"requirement": "Dependency", "status": "answered", "text": "50% share.",
         "evidence": [{"source": "E1", "segments": []}, {"source": "E2", "segments": []}]},
        finding("Comparison", source="E2"),
    ])
    answer, review = validate_response(["Dependency", "Comparison"], response, evidence)
    assert review["structural_status"] == "passed"
    assert "50% share." in answer
    refs = review["requirements"][0]["evidence_references"]
    assert [ref["planned_link"] for ref in refs] == [True, False]
    assert review["requirements"][0]["semantic_sufficiency"] == "not_assessed"


def test_segment_profile_includes_exact_available_behaviour_medians():
    evidence = segment_evidence()
    evidence["E1"]["payload"]["segments"][1].update({
        "median_revenue": "1234.56",
        "median_frequency": 42,
        "median_recency": 3,
        "median_basket_revenue": 12.34,
    })
    response = InvestigationResponse(findings=[
        finding("Customer value", segments=["@highest_revenue"]),
    ])
    answer, review = validate_response(["Customer value"], response, evidence)
    assert review["structural_status"] == "passed"
    assert "median household retailer revenue: $1,234.56" in answer
    assert "median distinct baskets per household: 42" in answer
    assert "median days since last recorded purchase: 3" in answer
    assert "median household-level average basket revenue: $12.34" in answer
    assert "Recency is relative to the final day of week 25" in answer


def test_department_report_preserves_endpoints_and_deduplicates_shared_evidence():
    evidence = {"E1": {
        "tool": "analyse_department_contributions", "call_id": "department-comparison",
        "requirements": ["Contribution", "Comparison"], "evidence_status": "verified",
        "payload": {
            "baseline_week": 10, "target_week": 11, "total_departments": 3,
            "omitted_revenue_change": -4,
            "departments": [
                {"department": "A", "baseline_revenue": 30, "target_revenue": 42.35,
                 "revenue_change": 12.35, "growth_pct": 41.1666667, "contribution_pct": 120},
                {"department": "B", "baseline_revenue": 0, "target_revenue": 2.10,
                 "revenue_change": 2.10, "growth_pct": None, "contribution_pct": 20},
            ],
        },
    }}
    response = InvestigationResponse(findings=[
        finding("Contribution", text="A was the largest contributor."),
        finding("Comparison", text="B started from zero."),
    ])
    answer, review = validate_response(["Contribution", "Comparison"], response, evidence)
    assert review["structural_status"] == "passed"
    assert answer.count("$42.35") == 1 and "$2.10" in answer
    assert "| B | $0.00 | $2.10 | +$2.10 | Unavailable | 20.00% |" in answer
    assert "Showing 2 of 3 departments." in answer
    assert "Net contribution of the omitted departments: -$4.00" in answer


def test_lmdi_report_renders_actual_contributions_not_model_selected_numbers():
    evidence = {"E1": {
        "tool": "decompose_revenue_change", "call_id": "lmdi",
        "requirements": ["Drivers"], "evidence_status": "verified",
        "payload": {
            "baseline_week": 10, "target_week": 11, "revenue_change": 100.0,
            "contributions": {"active_households": 12.34, "shopping_frequency": -2.34,
                              "mean_basket_revenue": 90.0},
            "contribution_pct": {"active_households": 12.34, "shopping_frequency": -2.34,
                                "mean_basket_revenue": 90.0},
        },
    }}
    response = InvestigationResponse(findings=[finding("Drivers", text="Basket revenue led.")])
    answer, review = validate_response(["Drivers"], response, evidence)
    assert review["structural_status"] == "passed"
    assert "+$12.34" in answer and "-$2.34" in answer and "+$90.00" in answer
    assert "not causal effects" in answer


def test_unscheduled_requirement_can_explain_limitations_but_not_claim_completion():
    evidence = segment_evidence()
    response = InvestigationResponse(findings=[
        finding("Customer value", segments=["Leading group"]),
        {"requirement": "Campaign effect", "status": "unsupported",
         "text": "Historical segmentation does not establish a causal campaign effect.",
         "evidence": [{"source": "E1", "segments": []}]},
    ])
    answer, review = validate_response(
        ["Customer value", "Campaign effect"], response, evidence,
        unmapped_requirements=["Campaign effect"],
    )
    assert review["structural_status"] == "passed"
    assert review["requirements"][1]["planned_mapping"] == "unscheduled"
    assert "Evidence insufficient." in answer
    response.findings[1].status = "answered"
    answer, review = validate_response(
        ["Customer value", "Campaign effect"], response, evidence,
        unmapped_requirements=["Campaign effect"],
    )
    assert review["structural_status"] == "failed"
    assert "could not validate" in answer
    assert "$8,500.25" in answer


def test_independent_report_keeps_valid_results_if_commentary_is_missing():
    evidence = {"E1": {
        "tool": "decompose_revenue_change", "call_id": "lmdi",
        "requirements": ["Drivers"], "evidence_status": "verified",
        "payload": {
            "baseline_week": 10, "target_week": 11, "revenue_change": 20.0,
            "contributions": {"shopping_frequency": 20.0},
        },
    }}
    answer, review = validate_response(["Drivers"], None, evidence)
    assert review["structural_status"] == "failed"
    assert "could not validate" in answer
    assert "+$20.00" in answer
    assert "not causal effects" in answer


def test_repeated_references_merge_named_segment_selections():
    response = InvestigationResponse(findings=[
        {"requirement": "Customer value", "status": "answered",
         "text": "Compare the leading customers with the rest.",
         "evidence": [
             {"source": "E1", "segments": ["@highest_revenue"]},
             {"source": "E1", "segments": ["Small group"]},
             {"source": "E1", "segments": ["Leading group"]},
         ]},
        {"requirement": "Customer behaviour", "status": "answered",
         "text": "The same cohort supports both analyses.",
         "evidence": [
             {"source": "E1", "segments": ["Leading group"]},
             {"source": "E1", "segments": ["Small group"]},
             {"source": "E1", "segments": ["Small group"]},
             {"source": "E1", "segments": ["Leading group"]},
         ]},
    ])
    answer, review = validate_response(
        ["Customer value", "Customer behaviour"], response, segment_evidence()
    )
    assert review["structural_status"] == "passed"
    assert not review["issues"]
    assert answer.count("$8,500.25") == 1 and answer.count("$1,500.00") == 1
    assert all(len(row["evidence_references"]) == 1 for row in review["requirements"])
    assert "merged 3 references" in review["requirements"][0]["notices"][0]
    assert "merged 4 references" in review["requirements"][1]["notices"][0]


@pytest.mark.parametrize("selections", [[["Leading group"], []], [[], ["Leading group"]]])
def test_full_profile_selector_survives_reference_merge(selections):
    response = InvestigationResponse(findings=[{
        "requirement": "Customer value", "status": "answered",
        "text": "Observed customer profile.",
        "evidence": [{"source": "E1", "segments": items} for items in selections],
    }])
    answer, review = validate_response(["Customer value"], response, segment_evidence())
    assert review["structural_status"] == "passed"
    selected = review["requirements"][0]["evidence_references"][0]["segment_selection"]
    assert selected["selection_mode"] == "full_profile"
    assert "$8,500.25" in answer and "$1,500.00" in answer


def test_duplicate_references_do_not_hide_unknown_or_invalid_sources():
    response = InvestigationResponse(findings=[{
        "requirement": "Anomaly", "status": "answered", "text": "Untrusted claim.",
        "evidence": [
            {"source": "E2", "segments": []},
            {"source": "E2", "segments": ["Not a segmentation tool"]},
            {"source": "made-up", "segments": []},
            {"source": "made-up", "segments": []},
        ],
    }])
    answer, review = validate_response(["Anomaly"], response, segment_evidence())
    assert review["structural_status"] == "failed"
    assert any("Segment selection is invalid" in issue for issue in review["issues"])
    assert any("Unknown evidence reference" in issue for issue in review["issues"])
    assert "Untrusted claim." not in answer
    assert "**Verified customer segment profile**" not in answer


def test_independent_verified_segment_profile_survives_synthesis_failure():
    answer, review = validate_response(["Customer value"], None, segment_evidence())
    assert review["structural_status"] == "failed"
    assert "could not validate" in answer
    assert "**Verified customer segment profile**" in answer
    assert "$8,500.25" in answer and "$1,500.00" in answer
    evidence = segment_evidence()
    evidence["E1"]["evidence_status"] = "failed"
    answer, review = validate_response(["Customer value"], None, evidence)
    assert review["structural_status"] == "failed"
    assert "$8,500.25" not in answer
