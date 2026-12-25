"""No-API tests for KPI rendering, conversational scope, and chart validation."""

import asyncio
import json

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.messages.utils import count_tokens_approximately

from src.agent import MAX_HISTORY_TOKENS, get_response, prepare_history
from src.visualisation import (
    VisualisationSpec, build_visualisation, collect_presentations,
)
from tests.evaluate_agent import evaluate_response, validate_arguments

NAMES = ["retailer_revenue", "active_households", "total_baskets", "average_basket_revenue"]
LABELS = ["Retailer Revenue", "Active Households", "Total Baskets", "Average Basket Revenue"]
TARGET = ["56043.66", 1331, 2677, 20.935248412401943]
BASELINE = ["44033.43", 1245, 2267, 19.42365681517424]


def payload(filters=None, segment=None, baseline_filters=None, values=TARGET):
    filters, segment = filters or {}, segment or {}
    records = [
        {"metric_id": name, "label": label, "unit": unit, "value": value,
         "filters": filters, "segment": segment, "limitations": []}
        for name, label, value, unit in zip(NAMES, LABELS, values, ["USD", "count", "count", "USD"])
    ]
    if baseline_filters is not None:
        records.extend(
            {**record, "filters": baseline_filters, "value": baseline_value}
            for record, baseline_value in zip(records[:4], BASELINE)
        )
    return {"metrics": records, "metric_ids": NAMES, "filters": filters,
            "segment": segment, "baseline_filters": baseline_filters, "notes": []}


def response_turn(data, call_id="kpi_1", question="Show Grocery KPIs"):
    args = {"filters": data["filters"], "segment": data["segment"],
            "baseline_filters": data["baseline_filters"]}
    return [
        HumanMessage(content=question),
        AIMessage(content="", tool_calls=[
            {"name": "show_kpis", "args": args, "id": call_id}
        ]),
        ToolMessage(name="show_kpis", tool_call_id=call_id,
                    content=json.dumps(data), artifact={"structured_content": data}),
    ]


def test_direct_kpi_has_no_repetitive_text():
    messages = response_turn(payload({"study_week": 92}, {"department": "GROCERY"}))
    assert get_response({"messages": messages}).answer == ""
    presentations, errors = collect_presentations(messages, messages)
    assert not errors
    cards = presentations[0]["output"]
    assert [card["metric_id"] for card in cards] == NAMES
    assert [card["value"] for card in cards] == TARGET


def test_case_insensitive_comparison_and_exact_references():
    messages = response_turn(payload({"study_week": 92}, {"department": "GROCERY"},
                                     {"study_week": 91}))
    spec = VisualisationSpec(source="show_kpis", kind="kpi", title="Grocery",
        metrics=NAMES, filters={"study_week": 92}, segment={"department": "grocery"},
        baseline_filters={"study_week": 91})
    cards = build_visualisation(spec, messages, tool_call_ids=["kpi_1"])
    assert [c["change_pct"] for c in cards] == pytest.approx(
        [27.28, 6.91, 18.09, 7.78], abs=0.01, rel=0
    )
    assert [c["baseline_value"] for c in cards] == BASELINE
    changed = spec.model_copy(update={"segment": {"department": "PRODUCE"}})
    with pytest.raises(ValueError, match="evidence"):
        build_visualisation(changed, messages)
    with pytest.raises(ValueError, match="evidence"):
        build_visualisation(spec, messages, tool_call_ids=["wrong"])


def test_null_is_distinct_from_zero():
    messages = response_turn(payload(values=[None, 0, 0, None]))
    cards = collect_presentations(messages, messages)[0][0]["output"]
    assert cards[0]["value"] is None
    assert cards[1]["value"] == 0


def test_bounded_history_retains_scope_and_exact_evidence():
    first = response_turn(payload(values=["8057463.08", 2500, 276484, 29.14]), "overall")
    second = response_turn(payload({"study_week": 92}, {"department": "GROCERY"}), "grocery")
    history = prepare_history(first + second)
    assert count_tokens_approximately(history) <= MAX_HISTORY_TOKENS
    assert any(m.type == "tool" and m.tool_call_id == "grocery" for m in history)
    assert history[-1].type == "ai"
    assert "GROCERY" in str(history)
    # A second compaction (as the Streamlit app performs) must not lose evidence.
    assert any(m.type == "tool" and m.tool_call_id == "grocery"
               for m in prepare_history(history))


def test_large_result_retains_intent_without_invalid_tool_pairs():
    messages = [
        HumanMessage(content="Plot weekly revenue for weeks 19 to 101"),
        AIMessage(content="", tool_calls=[{"name": "get_weekly_metrics",
            "args": {"start_week": 19, "end_week": 101}, "id": "large"}]),
        ToolMessage(name="get_weekly_metrics", tool_call_id="large",
                    content=json.dumps([{"revenue": i, "padding": "data " * 1000}
                                        for i in range(83)])),
        AIMessage(content="Revenue varies."),
    ]
    history = prepare_history(messages)
    assert count_tokens_approximately(history) <= MAX_HISTORY_TOKENS
    assert [m.type for m in history] == ["human", "ai"]
    assert "start_week" in history[-1].text
    assert "results not retained" in history[-1].text


def test_weekly_chart_and_incompatible_axes():
    rows = [{"study_week": 92, "revenue": 113192.87, "active_households": 1428},
            {"study_week": 91, "revenue": 86923.35, "active_households": 1342}]
    message = ToolMessage(name="get_weekly_metrics", tool_call_id="weekly",
                          content=json.dumps(rows), artifact={"structured_content": {"result": rows}})
    spec = VisualisationSpec(source="get_weekly_metrics", kind="line", title="Revenue rises",
                             x="study_week", y=["revenue"])
    figure = build_visualisation(spec, [message])
    assert list(figure.data[0].x) == [91, 92]
    assert list(figure.data[0].y) == [86923.35, 113192.87]
    mixed = spec.model_copy(update={"y": ["revenue", "active_households"]})
    with pytest.raises(ValueError, match="compatible"):
        build_visualisation(mixed, [message])


def test_department_and_lmdi_charts():
    department = ToolMessage(name="analyse_department_contributions", tool_call_id="d",
        content=json.dumps({"departments": [{"department": "GROCERY", "revenue_change": 12010.23}]}))
    lmdi = ToolMessage(name="decompose_revenue_change", tool_call_id="l",
        content=json.dumps({"contributions": {"mean_basket_revenue": 12689.38},
                            "contribution_pct": {"mean_basket_revenue": 48.3}}))
    for source, msg, x, y in (
        ("analyse_department_contributions", department, "department", "revenue_change"),
        ("decompose_revenue_change", lmdi, "driver", "contribution"),
    ):
        spec = VisualisationSpec(source=source, kind="bar", title="Revenue contribution", x=x, y=[y])
        assert len(build_visualisation(spec, [msg]).data[0].y) == 1


def test_failed_presentation_counts_as_error():
    error = ToolMessage(name="present_data", tool_call_id="failed",
                        content=json.dumps({"status": "error", "message": "No evidence"}))
    assert collect_presentations([error], [error])[0] == []
    assert "No evidence" in collect_presentations([error], [error])[1][0]


def test_evaluator_uses_rendered_cards_and_current_turn():
    old = response_turn(payload(values=["8057463.08", 2500, 276484, 29.14]), "old")
    new = response_turn(payload({"study_week": 92}, {"department": "GROCERY"}), "new")
    case = {"expected_values": [56043.66, 1331, 2677],
            "required_tools": ["calculate_metric"],
            "expected_tool_calls": [{"name": "calculate_metric",
                "args": {"name": "retailer_revenue", "filters": {"study_week": 92},
                         "segment": {"department": "Grocery"}}}]}
    report = evaluate_response(case, {"messages": old + new})
    assert report["numerical_pass"]
    assert not report["missing_tools"]
    assert not report["missing_tool_arguments"]
    assert report["tool_calls"] == 1
    assert report["model_calls"] == 1
    assert "8057463.08" not in report["answer"]


def test_direct_tool_stops_graph_without_second_model_call(monkeypatch):
    """Exercise the actual LangChain graph with a scripted model and MCP stub."""
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.outputs import ChatGeneration, ChatResult
    from langchain_core.tools import StructuredTool
    from src import agent

    class ScriptedModel(BaseChatModel):
        calls: int = 0

        @property
        def _llm_type(self):
            return "ruda-test"

        def bind_tools(self, tools, **kwargs):
            return self

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            self.calls += 1
            if self.calls != 1:
                raise AssertionError("Standalone KPI requests must not call the model twice.")
            return ChatResult(generations=[ChatGeneration(message=AIMessage(content="",
                tool_calls=[{"name": "show_kpis", "args": {
                    "filters": {"study_week": 92}, "segment": {"department": "Grocery"}
                }, "id": "direct"}]))])

    def show_kpis(filters: dict, segment: dict) -> dict:
        """Return verified KPI fixture."""
        return payload(filters, {"department": segment["department"].upper()})

    from contextlib import asynccontextmanager

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        @asynccontextmanager
        async def session(self, name):
            assert name == "retail"
            yield object()

    async def load_tools(session):
        return [StructuredTool.from_function(show_kpis)]

    model = ScriptedModel()
    monkeypatch.setattr(agent, "get_model", lambda provider: model)
    monkeypatch.setattr(agent, "MultiServerMCPClient", Client)
    monkeypatch.setattr(agent, "load_mcp_tools", load_tools)
    result = asyncio.run(agent.investigate("Show Grocery KPIs for week 92"))
    assert model.calls == 1
    assert result["messages"][-1].type == "tool"
    assert collect_presentations(result["messages"], result["messages"])[0]


def test_preset_overview_does_not_invoke_model(monkeypatch):
    from contextlib import asynccontextmanager
    from langchain_core.tools import StructuredTool
    from src import agent

    def show_kpis() -> dict:
        """Return the verified overall KPI fixture."""
        return payload(values=["8057463.08", 2500, 276484, 29.14])

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        @asynccontextmanager
        async def session(self, name):
            yield object()

    async def load_tools(session):
        return [StructuredTool.from_function(show_kpis)]

    def forbidden(*args, **kwargs):
        raise AssertionError("The preset must not initialise a paid model.")

    monkeypatch.setattr(agent, "get_model", forbidden)
    monkeypatch.setattr(agent, "MultiServerMCPClient", Client)
    monkeypatch.setattr(agent, "load_mcp_tools", load_tools)
    result = asyncio.run(agent.investigate("Retail performance", preset_overview=True))
    assert result["model_calls"] == 0
    presentations, errors = collect_presentations(result["messages"], result["messages"])
    assert not errors and presentations[0]["output"][0]["value"] == "8057463.08"


def test_streamlit_preset_renders_cards(monkeypatch):
    """Verify the UI consumes a direct tool result rather than final prose."""
    from pathlib import Path
    from streamlit.testing.v1 import AppTest
    from src import agent

    async def fake_investigate(question, provider=None, history=None, *, preset_overview=False):
        assert preset_overview
        return {
            "messages": response_turn(
                payload(values=["8057463.08", 2500, 276484, 29.14260166953603]),
                question=question,
            ),
            "model_calls": 0,
        }

    monkeypatch.setattr(agent, "investigate", fake_investigate)
    app = AppTest.from_file(str(Path(__file__).resolve().parents[1] / "app.py"),
                            default_timeout=15).run()
    assert not app.exception
    next(button for button in app.button if button.label == "Retail performance").click().run()
    assert not app.exception
    assert len(app.metric) == 4
    assert app.metric[0].value == "$8,057,463.08"


def test_chart_investigation_through_agent_graph(monkeypatch):
    """Exercise runtime evidence resolution through the actual graph, no API."""
    from contextlib import asynccontextmanager
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.outputs import ChatGeneration, ChatResult
    from langchain_core.tools import StructuredTool
    from src import agent

    class ChartModel(BaseChatModel):
        calls: int = 0

        @property
        def _llm_type(self):
            return "ruda-chart-test"

        def bind_tools(self, tools, **kwargs):
            return self

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            self.calls += 1
            if self.calls == 1:
                message = AIMessage(content="", tool_calls=[
                    {"name": "get_weekly_metrics", "args": {}, "id": "weekly"}
                ])
            elif self.calls == 2:
                message = AIMessage(content="", tool_calls=[
                    {"name": "present_data", "args": {"spec": {
                        "source": "get_weekly_metrics", "kind": "line",
                        "title": "Revenue rises in week 92", "x": "study_week", "y": ["revenue"]
                    }}, "id": "chart"}
                ])
            elif self.calls == 3:
                message = AIMessage(content="Revenue increased 30.2% in week 92.")
            else:
                raise AssertionError("Unexpected extra model call.")
            return ChatResult(generations=[ChatGeneration(message=message)])

    def get_weekly_metrics() -> list[dict]:
        """Return weekly fixture."""
        return [{"study_week": 91, "revenue": 86923.35},
                {"study_week": 92, "revenue": 113192.87}]

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        @asynccontextmanager
        async def session(self, name):
            yield object()

    async def load_tools(session):
        return [StructuredTool.from_function(get_weekly_metrics)]

    model = ChartModel()
    monkeypatch.setattr(agent, "get_model", lambda provider: model)
    monkeypatch.setattr(agent, "MultiServerMCPClient", Client)
    monkeypatch.setattr(agent, "load_mcp_tools", load_tools)
    result = asyncio.run(agent.investigate("Plot revenue for weeks 91 and 92"))
    assert model.calls == 3
    assert get_response(result).answer == "Revenue increased 30.2% in week 92."
    presentations, errors = collect_presentations(result["messages"], result["messages"])
    assert not errors and len(presentations) == 1
    assert list(presentations[0]["output"].data[0].y) == [86923.35, 113192.87]
