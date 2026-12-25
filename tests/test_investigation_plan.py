"""No-API tests for planning, evidence coverage and usage accounting."""

import asyncio
import json
from contextlib import asynccontextmanager
from types import SimpleNamespace

import pytest
from langchain_core.messages import AIMessage, ToolMessage

from src.investigation_plan import (
    InvestigationPlan, PlannedStep, should_plan, validate_plan, execute_plan, synthesise_plan,
)
from src.response_validation import InvestigationResponse


def make_fixture_plan():
    return InvestigationPlan(
        route="parallel", requirements=[
            "Summarise observed sales", "Identify revenue concentration",
            "Flag unusual trading periods",
        ],
        steps=[
            PlannedStep(requirements=["Summarise observed sales"], tool="calculate_metric",
                        arguments_json='{"name":"retailer_revenue"}'),
            PlannedStep(requirements=["Identify revenue concentration"], tool="analyse_customer_segments",
                        arguments_json="{}"),
            PlannedStep(requirements=["Flag unusual trading periods"], tool="detect_revenue_anomalies",
                        arguments_json='{"threshold":3.5}'),
        ], reason="Independent historical analyses",
    )


def test_planning_gate_preserves_existing_routes():
    assert should_plan("Prepare a briefing covering historical sales, customer concentration and unusual periods.", [])
    assert should_plan("Review revenue; identify our most valuable groups.", [])
    assert not should_plan("Compare Grocery and Produce revenue.", [])
    assert not should_plan("Show the same KPIs for Grocery", [])
    assert not should_plan("Show revenue and baskets.", [])
    assert not should_plan("Plot Grocery and Produce revenue trends and show a table.", [])
    assert not should_plan("Compare these results and explain the difference", ["history"])


def test_plan_validation_requires_every_requirement_and_allowlisted_tools():
    plan = make_fixture_plan()
    tools = {step.tool: object() for step in plan.steps}
    execution = validate_plan(plan, tools)
    calls = execution.calls
    assert [call["name"] for call in calls] == list(tools)
    assert len({call["id"] for call in calls}) == 3
    with pytest.raises(ValueError, match="Every planned requirement"):
        validate_plan(plan.model_copy(update={"steps": plan.steps[:2]}), tools)
    unsafe = plan.steps[0].model_copy(update={"tool": "run_sql"})
    with pytest.raises(ValueError, match="unavailable"):
        validate_plan(plan.model_copy(update={"steps": [unsafe, *plan.steps[1:]]}), tools)
    unknown = plan.steps[0].model_copy(update={"requirements": ["Unknown requirement"]})
    with pytest.raises(ValueError, match="declared requirement"):
        validate_plan(plan.model_copy(update={"steps": [unknown, *plan.steps[1:]]}), tools)
    empty = plan.steps[0].model_copy(update={"requirements": []})
    with pytest.raises(ValueError, match="declared requirement"):
        validate_plan(plan.model_copy(update={"steps": [empty, *plan.steps[1:]]}), tools)
    malformed = plan.steps[0].model_copy(update={"arguments_json": "[]"})
    with pytest.raises(ValueError, match="JSON object"):
        validate_plan(plan.model_copy(update={"steps": [malformed, *plan.steps[1:]]}), tools)


def fixture_tools(fail_segments=False):
    payloads = {
        "calculate_metric": {"metric_id": "retailer_revenue", "value": "8057463.08",
                             "unit": "USD", "filters": {}, "segment": {}},
        "analyse_customer_segments": {"eligible_households": 2491, "start_week": 19,
                                      "end_week": 101, "segments": [
                                          {"segment": "High-value frequent shoppers",
                                           "households": 915,
                                           "household_pct": 36.73, "revenue_pct": 71.49,
                                           "total_revenue": "5161901.16"}
                                      ]},
        "detect_revenue_anomalies": {"anomalies": [{"study_week": 92, "modified_z_score": 4.79}]},
    }

    class Tool:
        def __init__(self, name, payload):
            self.name = name
            self.description = name.replace("_", " ")
            self.args_schema = {"type": "object", "properties": {}}
            self.payload = payload
            self.calls = []

        async def ainvoke(self, call):
            self.calls.append(call)
            if self.name == "analyse_customer_segments" and fail_segments:
                return ToolMessage(name=self.name, tool_call_id=call["id"], status="error",
                                   content="Fixture failure.")
            return ToolMessage(
                name=self.name, tool_call_id=call["id"],
                content=json.dumps(self.payload),
                artifact={"structured_content": self.payload},
            )

    return [Tool(name, payload) for name, payload in payloads.items()]


def test_execution_reports_failed_requirement_without_requerying():
    tools = {tool.name: tool for tool in fixture_tools(fail_segments=True)}
    plan = make_fixture_plan()
    execution = validate_plan(plan, tools)
    calls = execution.calls
    results, coverage = asyncio.run(execute_plan(execution, tools))
    assert [item["status"] for item in coverage] == ["verified", "failed", "verified"]
    assert [result.tool_call_id for result in results] == [call["id"] for call in calls]
    from src.agent import get_response
    out = get_response({"messages": [AIMessage(content="Available findings.")],
                        "requirement_coverage": coverage})
    assert "Identify revenue concentration (failed)" in out.answer


def test_compound_agent_uses_two_model_calls_and_preserves_evidence(monkeypatch):
    from src import agent
    from tests.evaluate_agent import evaluate_response

    plan = make_fixture_plan()
    plan.requirements.append("Compare purchasing behaviour")
    # Include both an explicit multi-requirement step and a repeated query
    # from another step to exercise the same fallback that affected live runs.
    plan.steps[1].requirements.append("Compare purchasing behaviour")
    plan.steps.append(PlannedStep(
        requirements=["Compare purchasing behaviour"],
        tool="analyse_customer_segments", arguments_json="{}",
    ))

    class Model:
        calls = 0

        def with_structured_output(self, schema, include_raw):
            assert include_raw

            async def generate_plan(messages):
                self.calls += 1
                assert "customer revenue concentration" in messages[0].content.lower()
                return {
                    "parsed": plan,
                    "raw": AIMessage(content="planned", usage_metadata={
                        "input_tokens": 500, "output_tokens": 100, "total_tokens": 600,
                    }),
                    "parsing_error": None,
                }

            async def synthesise(messages):
                self.calls += 1
                assert all(value in messages[-1].content for value in [
                    "8057463.08", "71.49", "36.73", "4.79", "5161901.16",
                ])
                results = json.loads(messages[-1].content.split("Executed plan and evidence: ", 1)[1])
                assert len(results) == 3
                segments = next(row for row in results if row["tool"] == "analyse_customer_segments")
                assert segments["requirements"] == [
                    "Identify revenue concentration", "Compare purchasing behaviour",
                ]
                findings = [
                    {"requirement": "Summarise observed sales", "status": "answered",
                     "text": "Revenue $8,057,463.08.", "evidence": [{"source": "E1", "segments": []}]},
                    {"requirement": "Identify revenue concentration", "status": "answered",
                     "text": "Revenue is concentrated in the leading group.",
                     "evidence": [{"source": "E2", "segments": ["@highest_revenue"]}]},
                    {"requirement": "Flag unusual trading periods", "status": "answered",
                     "text": "Week 92 anomaly score 4.79.", "evidence": [{"source": "E3", "segments": []}]},
                    {"requirement": "Compare purchasing behaviour", "status": "partial",
                     "text": "Further purchasing behaviour comparisons require the relevant measures.",
                     "evidence": [{"source": "E2", "segments": ["@highest_revenue"]}]},
                ]
                return {
                    "parsed": InvestigationResponse(findings=findings),
                    "raw": AIMessage(content="", usage_metadata={
                        "input_tokens": 800, "output_tokens": 90, "total_tokens": 890,
                    }),
                    "parsing_error": None,
                }

            if schema is InvestigationPlan:
                return SimpleNamespace(ainvoke=generate_plan)
            assert schema is InvestigationResponse
            return SimpleNamespace(ainvoke=synthesise)

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        @asynccontextmanager
        async def session(self, name):
            yield object()

    async def load_tools(session):
        return fixture_tools()

    model = Model()
    monkeypatch.setattr(agent, "get_model", lambda provider: model)
    monkeypatch.setattr(agent, "MultiServerMCPClient", Client)
    monkeypatch.setattr(agent, "load_mcp_tools", load_tools)
    question = "Give me a briefing on historical sales, customer concentration, purchasing behaviour and unusual trading periods."
    result = asyncio.run(agent.investigate(question))
    assert model.calls == result["model_calls"] == 2
    assert all(item["status"] == "verified" for item in result["requirement_coverage"])
    report = evaluate_response({
        "expected_values": [8057463.08, 5161901.16, 36.73, 71.49, 92, 4.79],
        "required_tools": ["calculate_metric", "analyse_customer_segments", "detect_revenue_anomalies"],
    }, result)
    assert report["numerical_pass"] is True
    assert report["tool_calls"] == 3 and report["model_calls"] == 2
    assert report["total_tokens"] == 1490
    assert not report["missing_tools"] and not report["tool_errors"]
    assert len(report["requirement_coverage"]) == 4
    assert len({row["call_id"] for row in report["requirement_coverage"]}) == 3
    assert result["investigation_plan"]["validation"] == {
        "declared_requirement_mapping": "complete",
        "unique_queries": 3,
        "request_decomposition": "not_assessed",
        "evidence_sufficiency": "not_assessed",
        "response_completeness": "structural_checks_passed",
    }
    assert not report["response_validation_errors"]
    assert report["answer"].count("$5,161,901.16") == 1
    assert "Households first observed at or after week 19 are excluded." in report["answer"]
    assert result["messages"][-1].tool_calls == []


def test_equivalent_queries_merge_links_not_distinct_scopes():
    plan = InvestigationPlan(
        route="parallel",
        requirements=["Week 92 revenue", "Compare weeks", "Grocery revenue"],
        steps=[
            PlannedStep(requirements=["Week 92 revenue", "Compare weeks"],
                        tool="calculate_metric",
                        arguments_json='{"name":"retailer_revenue","filters":{"study_week":92}}'),
            PlannedStep(requirements=["Compare weeks", "Week 92 revenue"],
                        tool="calculate_metric",
                        arguments_json='{"filters": {"study_week": 92}, "name": "retailer_revenue"}'),
            PlannedStep(requirements=["Compare weeks"], tool="calculate_metric",
                        arguments_json='{"name":"retailer_revenue","filters":{"study_week":91}}'),
            PlannedStep(requirements=["Grocery revenue"], tool="calculate_metric",
                        arguments_json='{"name":"retailer_revenue","filters":{"study_week":92},"segment":{"department":"GROCERY"}}'),
        ],
        reason="Shared week 92 total and distinct comparison scopes",
    )
    execution = validate_plan(plan, {"calculate_metric": object()})
    assert len(execution.calls) == 3
    ids = [call["id"] for call in execution.calls]
    assert execution.requirements_by_call == {
        ids[0]: ["Week 92 revenue", "Compare weeks"],
        ids[1]: ["Compare weeks"],
        ids[2]: ["Grocery revenue"],
    }


def test_unique_query_budget_is_not_a_requirement_link_budget():
    step = PlannedStep(requirements=["Revenue"], tool="calculate_metric",
                       arguments_json='{"name":"retailer_revenue"}')
    plan = InvestigationPlan(
        route="parallel", requirements=["Revenue"],
        steps=[step] * 9, reason="Repeated identical query",
    )
    tools = {"calculate_metric": object()}
    execution = validate_plan(plan, tools)
    assert len(execution.calls) == 1
    assert list(execution.requirements_by_call.values()) == [["Revenue"]]
    plan.steps = [
        step.model_copy(update={"arguments_json": json.dumps({
            "name": "retailer_revenue", "filters": {"study_week": week},
        })})
        for week in range(20, 29)
    ]
    with pytest.raises(ValueError, match="unique query budget"):
        validate_plan(plan, tools)


@pytest.mark.parametrize("fail_segments", [False, True])
def test_shared_evidence_retrieved_once_and_linked_to_every_requirement(fail_segments):
    tools = {tool.name: tool for tool in fixture_tools(fail_segments=fail_segments)}
    requirements = ["Identify valuable shoppers", "Compare purchasing behaviour",
                    "Measure customer concentration", "Flag unusual periods"]
    plan = InvestigationPlan(
        route="parallel", requirements=requirements,
        steps=[
            PlannedStep(requirements=requirements[:2], tool="analyse_customer_segments",
                        arguments_json="{}"),
            PlannedStep(requirements=requirements[1:3], tool="analyse_customer_segments",
                        arguments_json=" { } "),
            PlannedStep(requirements=[requirements[3]], tool="detect_revenue_anomalies",
                        arguments_json='{"threshold":3.5}'),
        ], reason="Independent customer and trading analysis",
    )
    execution = validate_plan(plan, tools)
    messages, coverage = asyncio.run(execute_plan(execution, tools))
    assert len(messages) == len(execution.calls) == 2
    assert len(tools["analyse_customer_segments"].calls) == 1
    assert len(tools["detect_revenue_anomalies"].calls) == 1
    assert [record["requirement"] for record in coverage] == requirements
    customer_id = messages[0].tool_call_id
    assert [row["call_id"] for row in coverage[:3]] == [customer_id] * 3
    expected = "failed" if fail_segments else "verified"
    assert {row["status"] for row in coverage[:3]} == {expected}
    assert {row["execution_status"] for row in coverage[:3]} == {
        "error" if fail_segments else "success"
    }
    assert coverage[3]["call_id"] == messages[1].tool_call_id
    assert coverage[3]["status"] == "verified"

    class Model:
        def with_structured_output(self, schema, include_raw):
            assert schema is InvestigationResponse and include_raw

            async def synthesise(messages):
                data = json.loads(messages[-1].content.split("Executed plan and evidence: ", 1)[1])
                assert len(data) == 2
                assert data[0]["requirements"] == requirements[:3]
                assert data[0]["tool"] == "analyse_customer_segments"
                assert data[0]["evidence_status"] == expected
                assert data[1]["requirements"] == [requirements[3]]
                assert data[1]["result"]["anomalies"][0]["study_week"] == 92
                if not fail_segments:
                    assert data[0]["result"]["segments"][0]["total_revenue"] == "5161901.16"
                    assert messages[-1].content.count("5161901.16") == 1
                findings = [
                    {"requirement": label,
                     "status": "unsupported" if fail_segments else "answered",
                     "text": "Segment evidence is unavailable." if fail_segments else "Customer concentration finding.",
                     "evidence": [{"source": "E1", "segments": [] if fail_segments else ["@highest_revenue"]}]}
                    for label in requirements[:3]
                ]
                findings.append({"requirement": requirements[3], "status": "answered",
                                 "text": "Week 92 was unusual.", "evidence": [{"source": "E2", "segments": []}]})
                return {"parsed": InvestigationResponse(findings=findings),
                        "raw": AIMessage(content=""), "parsing_error": None}
            return SimpleNamespace(ainvoke=synthesise)

    answer, review = asyncio.run(synthesise_plan(Model(), "Governed rules", "Analytical request",
                                                coverage, messages))
    assert review["structural_status"] == "passed"
    assert "Week 92 was unusual." in answer.text
    assert answer.text.count("$5,161,901.16") == (0 if fail_segments else 1)
    if fail_segments:
        assert "Evidence insufficient." in answer.text


def test_successful_execution_does_not_mean_evidence_is_available():
    tools = {tool.name: tool for tool in fixture_tools()}
    tools["calculate_metric"].payload = {"value": None}
    execution = validate_plan(make_fixture_plan(), tools)
    _, coverage = asyncio.run(execute_plan(execution, tools))
    assert coverage[0]["execution_status"] == "success"
    assert coverage[0]["status"] == "unavailable"


def test_preflight_rejects_oversized_batch_before_any_execution():
    names = ["retailer_revenue"] * 7
    tool = SimpleNamespace(args_schema={
        "type": "object",
        "properties": {"names": {"type": "array", "items": {"type": "string"},
                                  "minItems": 1, "maxItems": 6}},
        "required": ["names"],
    })
    plan = InvestigationPlan(
        route="parallel", requirements=["Metrics"],
        steps=[PlannedStep(requirements=["Metrics"], tool="calculate_metrics",
                           arguments_json=json.dumps({"names": names}))],
        reason="Test schema bound",
    )
    with pytest.raises(ValueError, match="invalid names"):
        validate_plan(plan, {"calculate_metrics": tool})


def test_preflight_compiles_governed_metric_scopes_without_database():
    from src.semantic_engine import SemanticEngine
    from src.investigation_plan import validate_tool_arguments
    engine = SemanticEngine()
    tool = SimpleNamespace(args_schema={"type": "object"})
    validate_tool_arguments(tool, "calculate_metrics", {
        "names": ["retailer_revenue", "total_baskets"],
        "filters": {"study_week": 92},
    }, engine)
    with pytest.raises(ValueError, match="Unsupported filter"):
        validate_tool_arguments(tool, "calculate_metrics", {
            "names": ["retailer_revenue", "coupon_redemption_events"],
            "filters": {"study_week": 92},
        }, engine)
    with pytest.raises(ValueError, match="scopes must differ"):
        validate_tool_arguments(tool, "calculate_metrics", {
            "names": ["retailer_revenue"], "filters": {"study_week": 92},
            "baseline_filters": {"study_week": 92},
        }, engine)


def test_partial_plan_preserves_valid_queries_and_audits_unscheduled_requirements():
    plan = make_fixture_plan()
    tools = {tool.name: tool for tool in fixture_tools()}
    plan.requirements.append("Assess future campaign effects")
    execution = validate_plan(plan, tools, allow_partial=True)
    assert execution.unmapped_requirements == ["Assess future campaign effects"]
    assert len(execution.calls) == 3
    messages, coverage = asyncio.run(execute_plan(execution, tools))
    assert all(row["status"] == "verified" for row in coverage)
    assert all(len(tool.calls) == 1 for tool in tools.values())

    class Model:
        def with_structured_output(self, schema, include_raw):
            async def synthesise(messages):
                assert 'Requirements without dedicated queries: ["Assess future campaign effects"]' in messages[-1].content
                findings = [
                    {"requirement": label, "status": "answered",
                     "text": "Observed evidence.", "evidence": [
                         {"source": f"E{index}", "segments": []}]}
                    for index, label in enumerate(plan.requirements[:3], 1)
                ]
                findings.append({"requirement": plan.requirements[3], "status": "unsupported",
                                 "text": "Historical results do not establish future campaign effects.",
                                 "evidence": [{"source": "E2", "segments": []}]})
                return {"parsed": InvestigationResponse(findings=findings),
                        "raw": AIMessage(content=""), "parsing_error": None}
            return SimpleNamespace(ainvoke=synthesise)

    answer, review = asyncio.run(synthesise_plan(
        Model(), "Governed rules", "Analytical request", coverage, messages,
        requirements=plan.requirements,
        unmapped_requirements=execution.unmapped_requirements,
    ))
    assert review["structural_status"] == "passed"
    assert review["requirements"][-1]["planned_mapping"] == "unscheduled"
    assert "Evidence insufficient." in answer.text
    assert all(len(tool.calls) == 1 for tool in tools.values())
