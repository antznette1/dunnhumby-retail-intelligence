"""Offline regression checks for model-context compression and full evidence."""

import asyncio
import json
from contextlib import asynccontextmanager
from decimal import Decimal

import pytest
from langchain_core.messages import AIMessage, HumanMessage, ToolMessage
from langchain_core.messages.utils import count_tokens_approximately

from src.agent import MAX_HISTORY_TOKENS, prepare_history
from src.tool_context import compact_tool_message, model_payload
from src.visualisation import VisualisationSpec, build_visualisation, get_payload


def weekly_rows():
    return [
        {
            "study_week": week,
            "revenue": round(80000 + week * 123.45, 2),
            "active_households": 1200 + week,
            "baskets": 2400 + week,
            "baskets_per_household": 2.012345678901234,
            "average_basket_revenue": 31.234567890123456,
            "observed_days": 3 if week in (1, 102) else 7,
            "is_partial_week": week in (1, 102),
        }
        for week in range(1, 103)
    ]


def expected_total(rows):
    return str(sum(Decimal(str(row["revenue"])) for row in rows).quantize(Decimal("0.01")))


def test_long_weekly_context_is_compact_but_chart_has_every_row():
    rows = weekly_rows()
    original = ToolMessage(
        name="get_weekly_metrics", tool_call_id="weekly",
        content=json.dumps(rows, indent=2),
        artifact={"structured_content": {"result": rows}, "metadata": "retained"},
    )
    compact = compact_tool_message(original)
    view = json.loads(compact.content)
    assert view["retailer_revenue"] == expected_total(rows)
    assert view["observed_weeks"] == 102
    assert view["partial_weeks"] == [1, 102]
    assert view["highest_fully_observed_week"]["study_week"] == 101
    assert view["start_week"] == 1 and view["end_week"] == 102
    assert "rows" not in view
    assert "active_households" not in view  # no additive household total
    assert compact.artifact["metadata"] == "retained"
    assert compact.tool_call_id == original.tool_call_id
    assert get_payload(compact) == rows
    assert count_tokens_approximately([compact]) < count_tokens_approximately([original]) / 3

    spec = VisualisationSpec(
        source="get_weekly_metrics", kind="line", title="Trend",
        x="study_week", y=["revenue"],
    )
    figure = build_visualisation(spec, [compact])
    assert list(figure.data[0].x) == list(range(1, 103))
    assert list(figure.data[0].y) == [row["revenue"] for row in rows]


def test_short_ranges_explicit_detail_errors_and_missing_weeks():
    rows = weekly_rows()
    view, mode = model_payload("get_weekly_metrics", rows[:12])
    assert view == rows[:12] and mode == "compact_json"
    view, mode = model_payload("get_weekly_metrics", rows, weekly_records=True)
    assert view == rows and mode == "compact_json"

    non_contiguous = rows[:20] + rows[21:]
    view, mode = model_payload("get_weekly_metrics", non_contiguous)
    assert view["missing_weeks"] == [21]
    assert view["retailer_revenue"] == expected_total(non_contiguous)

    invalid = [{**row, "revenue": None} if i == 0 else row
               for i, row in enumerate(rows)]
    assert model_payload("get_weekly_metrics", invalid) == (invalid, "compact_json")
    duplicates = rows + [rows[0]]
    assert model_payload("get_weekly_metrics", duplicates) == (duplicates, "compact_json")
    error = ToolMessage(name="get_weekly_metrics", tool_call_id="err",
                        content="A tool failure", status="error")
    assert compact_tool_message(error) is error


def test_business_context_does_not_repeat_rule_instructions():
    data = {"dataset": {"name": "Retail"}, "study_calendar": {"last_week": 102},
            "rules": [{"id": "BR001", "title": "Revenue", "severity": "error",
                       "instruction": "Revenue is not profit."}],
            "unsupported_metrics": {"profit": {"reason": "Missing cost"}}}
    message = ToolMessage(name="get_business_context", tool_call_id="context",
                          content=json.dumps(data))
    compact = compact_tool_message(message)
    view = json.loads(compact.content)
    assert view["rules"] == [{"id": "BR001", "title": "Revenue", "severity": "error"}]
    assert view["unsupported_metrics"] == data["unsupported_metrics"]
    assert get_payload(compact) == data


def test_follow_up_history_does_not_expand_the_full_result():
    rows = weekly_rows()
    message = ToolMessage(name="get_weekly_metrics", tool_call_id="weekly",
                          content=json.dumps(rows))
    turn = [
        HumanMessage(content="Summarise historical revenue."),
        AIMessage(content="", tool_calls=[
            {"name": "get_weekly_metrics", "args": {}, "id": "weekly"},
        ]),
        compact_tool_message(message),
        AIMessage(content="Historical performance summary."),
    ]
    history = prepare_history(prepare_history(turn))
    assert count_tokens_approximately(history) <= MAX_HISTORY_TOKENS
    retained = next(m for m in history if m.type == "tool")
    assert retained.tool_call_id == "weekly"
    assert json.loads(retained.content)["retailer_revenue"] == expected_total(rows)
    assert get_payload(retained) == rows


@pytest.mark.warehouse
def test_historical_weekly_total_reconciles_to_governed_revenue():
    from src.mcp_server import get_weekly_metrics, calculate_metric

    rows = get_weekly_metrics()
    view, mode = model_payload("get_weekly_metrics", rows)
    total = calculate_metric("retailer_revenue")["value"]
    assert mode == "weekly_summary"
    assert view["record_count"] == 102
    assert Decimal(view["retailer_revenue"]) == Decimal(str(total)) == Decimal("8057463.08")
    assert view["partial_weeks"] == [1, 102]
    assert view["highest_fully_observed_week"]["study_week"] == 92


def test_agent_compresses_before_second_model_call(monkeypatch):
    """Exercise the actual agent middleware without a provider or MCP network."""
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.outputs import ChatGeneration, ChatResult
    from langchain_core.tools import StructuredTool
    from src import agent
    from src.visualisation import collect_presentations
    from tests.evaluate_agent import evaluate_response

    rows = weekly_rows()
    total = expected_total(rows)

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        @asynccontextmanager
        async def session(self, name):
            yield object()

    def get_weekly_metrics() -> str:
        """Return the full verified weekly fixture."""
        return json.dumps(rows)

    async def load_tools(session):
        return [StructuredTool.from_function(get_weekly_metrics)]

    class BriefingModel(BaseChatModel):
        calls: int = 0

        @property
        def _llm_type(self):
            return "ruda-compression-test"

        def bind_tools(self, tools, **kwargs):
            return self

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            self.calls += 1
            if self.calls == 1:
                response = AIMessage(content="", tool_calls=[
                    {"name": "get_weekly_metrics", "args": {}, "id": "weekly"},
                ])
            elif self.calls == 2:
                tool = next(m for m in messages if m.type == "tool" and m.name == "get_weekly_metrics")
                assert json.loads(tool.content)["retailer_revenue"] == total
                assert json.loads(tool.content)["model_view"] == "weekly_summary"
                response = AIMessage(content="", tool_calls=[
                    {"name": "present_data", "id": "chart", "args": {"spec": {
                        "source": "get_weekly_metrics", "kind": "line",
                        "title": "Weekly revenue trend", "x": "study_week", "y": ["revenue"],
                    }}},
                ])
            elif self.calls == 3:
                response = AIMessage(content=f"Observed retailer revenue: USD {total}.")
            else:
                raise AssertionError("Unexpected extra model call")
            return ChatResult(generations=[ChatGeneration(message=response)])

    model = BriefingModel()
    monkeypatch.setattr(agent, "get_model", lambda provider: model)
    monkeypatch.setattr(agent, "MultiServerMCPClient", Client)
    monkeypatch.setattr(agent, "load_mcp_tools", load_tools)

    result = asyncio.run(agent.investigate("Show historical revenue and plot all weeks."))
    messages = result["messages"]
    assert model.calls == 3
    assert get_payload(next(m for m in messages if m.type == "tool" and m.name == "get_weekly_metrics")) == rows
    presentations, errors = collect_presentations(messages, messages)
    assert not errors and len(presentations) == 1
    assert len(presentations[0]["output"].data[0].y) == 102
    report = evaluate_response({"expected_values": [float(total)], "required_tools": []}, result)
    assert report["numerical_pass"] is True
    assert report["tool_context"][0]["mode"] == "weekly_summary"
    assert report["tool_context"][0]["full_payload_chars"] > report["tool_context"][0]["model_payload_chars"]
