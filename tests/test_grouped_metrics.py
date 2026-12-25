"""Grouped queries preserve scope, grain, coverage and verified chart data."""

import json
from decimal import Decimal

import pytest
from langchain_core.messages import ToolMessage

from src.semantic_engine import SemanticEngine
from src.visualisation import VisualisationSpec, build_visualisation, collect_presentations
from tests.test_semantic_engine import engine  # Reuse the existing DuckDB fixture.


def test_grouped_revenue_reconciles(engine):
    result = engine.execute_grouped_metric("retailer_revenue", ["department"])
    assert result["rows"] == [
        {"department": "GROCERY", "retailer_revenue": Decimal("55.00")},
        {"department": "PRODUCE", "retailer_revenue": Decimal("62.00")},
    ]
    assert sum(row["retailer_revenue"] for row in result["rows"]) == (
        engine.execute_metric("retailer_revenue")["value"]
    )


def test_grouped_weekly_scope(engine):
    result = engine.execute_grouped_metric(
        "retailer_revenue", ["study_week"], {"study_week": [91, 92]},
        {"department": " grocery "},
    )
    assert result["rows"] == [
        {"study_week": 91, "retailer_revenue": Decimal("10.00")},
        {"study_week": 92, "retailer_revenue": Decimal("45.00")},
    ]
    assert result["segment"] == {"department": "GROCERY"}
    assert "GROCERY" not in result["sql"]
    assert result["parameters"][:3] == [91, 92, "GROCERY"]


def test_grouped_metrics_recalculate_at_correct_grain(engine):
    # Baskets overlap between departments. Their distinct counts must not be
    # summed to produce a retailer-wide basket count.
    count = engine.execute_grouped_metric("total_baskets", ["department"])
    assert [row["total_baskets"] for row in count["rows"]] == [3, 2]
    assert engine.execute_metric("total_baskets")["value"] == 3
    assert any("Non-additive" in note for note in count["notes"])

    mean = engine.execute_grouped_metric("average_basket_revenue", ["department"])
    assert [row["average_basket_revenue"] for row in mean["rows"]] == pytest.approx(
        [55 / 3, 31.0]
    )

    # Grocery basket revenues: 10, 30, 15. Produce basket revenues: 12, 50.
    median = engine.execute_grouped_metric("median_basket_revenue", ["department"])
    assert [float(row["median_basket_revenue"]) for row in median["rows"]] == [15, 31]


def test_rank_and_limit_are_explicit(engine, monkeypatch):
    result = engine.execute_grouped_metric(
        "retailer_revenue", ["department"], order="highest", limit=1
    )
    assert result["rows"][0]["department"] == "PRODUCE"
    assert result["total_groups"] == 2
    assert "Showing 1 of 2" in result["notes"][0]
    lowest = engine.execute_grouped_metric(
        "retailer_revenue", ["department"], order="lowest", limit=1
    )
    assert lowest["rows"][0]["department"] == "GROCERY"

    monkeypatch.setattr("src.semantic_engine.MAX_GROUP_ROWS", 1)
    with pytest.raises(ValueError, match="Narrow the scope"):
        engine.execute_grouped_metric("retailer_revenue", ["department"])


@pytest.mark.parametrize("metric,dimensions,kwargs", [
    ("retailer_revenue", ["department; DROP TABLE mart.fact_transaction"], {}),
    ("retailer_revenue", ["department", "department"], {}),
    ("retailer_revenue", ["department", "study_week", "brand"], {}),
    ("retailer_revenue", ["household_key"], {}),
    ("retailer_revenue", ["department"], {"order": "arbitrary SQL"}),
    ("retailer_revenue", ["department"], {"limit": 121}),
    ("basket_penetration", ["department"], {}),
    ("profit", ["department"], {}),
    ("coupon_redemption_events", ["department"], {}),
])
def test_grouped_rejects_unsupported_requests(engine, metric, dimensions, kwargs):
    with pytest.raises(ValueError):
        engine.compile_grouped_metric(metric, dimensions, **kwargs)


def test_grouped_no_data_is_not_zero(engine):
    result = engine.execute_grouped_metric(
        "retailer_revenue", ["study_week"], {"study_week": 102},
        {"department": "GROCERY"},
    )
    assert result["rows"] == []
    assert result["total_groups"] == 0
    assert any("No observed" in note for note in result["notes"])
    with pytest.raises(ValueError, match="Unknown department"):
        engine.execute_grouped_metric(
            "retailer_revenue", ["study_week"], segment={"department": "NOT VALID"}
        )


def tool_message(result, call_id):
    payload = {key: value for key, value in result.items() if key not in {"sql", "parameters"}}
    return ToolMessage(name="group_metric", tool_call_id=call_id,
                       content=json.dumps(payload, default=str))


def test_grouped_chart_keeps_dimensions_and_exact_scope(engine):
    result = engine.execute_grouped_metric(
        "retailer_revenue", ["study_week", "department"], {"study_week": [91, 92]}
    )
    correct = tool_message(result, "correct")
    wrong_scope = tool_message(engine.execute_grouped_metric(
        "retailer_revenue", ["study_week", "department"], {"study_week": [92]}
    ), "wrong")
    spec = VisualisationSpec(
        source="group_metric", kind="line", title="Department revenue",
        group_by=["study_week", "department"], filters={"study_week": [91, 92]},
        x="study_week", y=["retailer_revenue"],
    )
    figure = build_visualisation(spec, [correct, wrong_scope])
    series = {trace.name: list(trace.y) for trace in figure.data}
    assert series == {"GROCERY": [10.0, 45.0], "PRODUCE": [12.0, 50.0]}
    assert figure.layout.yaxis.title.text == "Retailer Revenue (USD)"
    with pytest.raises(ValueError, match="evidence"):
        build_visualisation(spec, [wrong_scope])

    table = spec.model_copy(update={"kind": "table", "columns": [
        "study_week", "department", "retailer_revenue"
    ]})
    assert len(build_visualisation(table, [correct])) == 4
    with pytest.raises(ValueError):
        build_visualisation(table.model_copy(update={"columns": ["study_week", "retailer_revenue"]}),
                            [correct])

    rendered = ToolMessage(name="present_data", tool_call_id="rendered", content=json.dumps({
        "status": "success", "tool_call_id": "correct", "visualisation": spec.model_dump()
    }))
    presentations, errors = collect_presentations([rendered], [correct, rendered])
    assert not errors
    assert "study week" in presentations[0]["notes"][0]


@pytest.mark.warehouse
def test_grouped_historical_baselines():
    engine = SemanticEngine()
    ranked = engine.execute_grouped_metric(
        "retailer_revenue", ["department"], order="highest", limit=5
    )
    assert [(row["department"], row["retailer_revenue"]) for row in ranked["rows"]] == [
        ("GROCERY", Decimal("4093814.14")),
        ("DRUG GM", Decimal("1055358.03")),
        ("PRODUCE", Decimal("557452.11")),
        ("MEAT", Decimal("548786.81")),
        ("KIOSK-GAS", Decimal("544222.28")),
    ]
    assert ranked["total_groups"] == 44

    weekly = engine.execute_grouped_metric(
        "retailer_revenue", ["study_week"], {"study_week": [89, 90, 91, 92]},
        {"department": "Grocery"},
    )
    assert [row["retailer_revenue"] for row in weekly["rows"]] == [
        Decimal("46668.12"), Decimal("47733.38"),
        Decimal("44033.43"), Decimal("56043.66"),
    ]


def test_partial_week_comparison_has_neutral_header(engine, monkeypatch):
    import duckdb
    from src import mcp_server

    with duckdb.connect(str(engine.database_path)) as conn:
        conn.execute("INSERT INTO mart.fact_transaction VALUES (102, 711, 1, 13, 1, 1, 5.00)")
    monkeypatch.setattr(mcp_server, "engine", engine)
    data = mcp_server.show_kpis(
        filters={"study_week": 102}, baseline_filters={"study_week": 92},
        segment={"department": "GROCERY"},
    )
    assert data["partial_comparison"]
    assert any("not like-for-like" in note for note in data["notes"])
    message = ToolMessage(name="show_kpis", tool_call_id="partial",
                          content=json.dumps(data))
    presentations, errors = collect_presentations([message], [message])
    assert not errors
    assert presentations[0]["title"] == "Grocery comparison includes a partial week"
    assert presentations[0]["output"][0]["change_pct"] < 0


def test_grouped_chart_with_metric_mistaken_for_collection_key():
    """Reproduce the real failed Grocery presentation, without an LLM."""
    data = {
        "metric_id": "retailer_revenue",
        "label": "Retailer Revenue",
        "unit": "USD",
        "group_by": ["study_week"],
        "filters": {"study_week": [89, 90, 91, 92]},
        "segment": {"department": "GROCERY"},
        "order": "dimension",
        "limit": None,
        "total_groups": 4,
        "rows": [
            {"study_week": 89, "retailer_revenue": "46668.12"},
            {"study_week": 90, "retailer_revenue": "47733.38"},
            {"study_week": 91, "retailer_revenue": "44033.43"},
            {"study_week": 92, "retailer_revenue": "56043.66"},
        ],
        "notes": [],
    }
    source = tool_message(data, "grocery")
    spec = VisualisationSpec(
        source="group_metric", kind="line",
        title="Grocery retailer revenue rose to $56.0K in week 92 after a week 91 dip",
        data_key="retailer_revenue",
        x="study_week", y=["retailer_revenue"],
        filters=data["filters"], segment=data["segment"],
        group_by=data["group_by"],
    )
    frame = build_visualisation(spec, [source], validate_only=True)
    assert frame["study_week"].tolist() == [89, 90, 91, 92]
    assert frame["retailer_revenue"].tolist() == [46668.12, 47733.38, 44033.43, 56043.66]

    presentation = ToolMessage(name="present_data", tool_call_id="chart", content=json.dumps({
        "status": "success", "tool_call_id": "grocery", "visualisation": spec.model_dump(),
    }))
    rendered, errors = collect_presentations([presentation], [source, presentation])
    assert not errors
    assert list(rendered[0]["output"].data[0].y) == frame["retailer_revenue"].tolist()


def test_weekly_chart_ignores_collection_key_for_top_level_records():
    source = ToolMessage(name="get_weekly_metrics", tool_call_id="weekly", content=json.dumps([
        {"study_week": 91, "revenue": 86923.35},
        {"study_week": 92, "revenue": 113192.87},
    ]))
    spec = VisualisationSpec(
        source="get_weekly_metrics", kind="line", title="Weekly revenue",
        data_key="revenue", x="study_week", y=["revenue"],
    )
    frame = build_visualisation(spec, [source], validate_only=True)
    assert frame["revenue"].tolist() == [86923.35, 113192.87]


def comparison_evidence():
    """Exact separate query results from the live Grocery/Produce failure."""
    weeks = [89, 90, 91, 92]
    def payload(department, values):
        return {
            "metric_id": "retailer_revenue", "label": "Retailer Revenue",
            "unit": "USD", "group_by": ["study_week"],
            "filters": {"study_week": weeks}, "segment": {"department": department},
            "order": "dimension", "limit": None, "total_groups": 4,
            "rows": [{"study_week": week, "retailer_revenue": value}
                     for week, value in zip(weeks, values)],
            "notes": [],
        }
    grocery = tool_message(payload("GROCERY", ["46668.12", "47733.38", "44033.43", "56043.66"]), "grocery")
    produce = tool_message(payload("PRODUCE", ["5643.15", "5370.57", "5261.60", "7578.92"]), "produce")
    spec = VisualisationSpec(
        source="group_metric", kind="line",
        title="Grocery vs Produce retailer revenue trends, weeks 89-92",
        data_key="retailer_revenue", x="study_week", y=["retailer_revenue"],
        filters={"study_week": weeks}, group_by=["study_week"],
        segment={"department": "GROCERY"},
    )
    return grocery, produce, spec


def test_grouped_parallel_results_render_both_series_and_insight():
    from types import SimpleNamespace
    from langchain_core.messages import AIMessage, HumanMessage
    from src.visualisation import present_data
    from src.agent import get_response

    grocery, produce, spec = comparison_evidence()
    turn = [HumanMessage(content="Plot Grocery and Produce on the same chart."), grocery, produce]
    result = present_data.func(spec, SimpleNamespace(state={"messages": turn}))
    assert result["status"] == "success", result
    assert result["tool_call_ids"] == ["grocery", "produce"]
    assert result["displayed_scope"]["segment"] == {"department": ["GROCERY", "PRODUCE"]}
    assert "27.28%" in result["summary"] and "44.04%" in result["summary"]

    rendered = ToolMessage(name="present_data", tool_call_id="present", content=json.dumps(result))
    messages = [*turn, rendered, AIMessage(content="")]
    presentations, errors = collect_presentations(messages, messages)
    assert not errors
    figure = presentations[0]["output"]
    assert {trace.name: list(trace.y) for trace in figure.data} == {
        "GROCERY": [46668.12, 47733.38, 44033.43, 56043.66],
        "PRODUCE": [5643.15, 5370.57, 5261.60, 7578.92],
    }
    assert "Grocery +27.3%" in figure.layout.title.text
    assert "Produce +44.0%" in figure.layout.title.text
    assert "PRODUCE" in presentations[0]["notes"][0]
    assert get_response({"messages": messages}).answer == result["summary"]


def test_grouped_composition_excludes_history_incompatible_results_and_separate_charts():
    from langchain_core.messages import HumanMessage
    from src.visualisation import grouped_evidence, get_payload

    grocery, produce, spec = comparison_evidence()
    # A prior Produce result is not automatically included in a new Grocery request.
    history = [HumanMessage(content="Produce"), produce, HumanMessage(content="Grocery"), grocery]
    figure = build_visualisation(spec, history)
    assert len(figure.data) == 1
    assert "Produce" not in figure.layout.title.text

    # The opt-out allows users to explicitly request separate charts.
    separate = spec.model_copy(update={"combine_series": False})
    assert len(build_visualisation(separate, [grocery, produce]).data) == 1

    # Other filters, metric IDs, group grain, and truncated rankings cannot join.
    for changed in (
        {"filters": {"study_week": [91, 92]}},
        {"metric_id": "average_basket_revenue"},
        {"group_by": ["study_week", "department"]},
        {"limit": 4},
        {"segment": {"department": "PRODUCE", "brand": "NATIONAL"}},
    ):
        incompatible = tool_message({**get_payload(produce), **changed}, "incompatible")
        grouped, refs = grouped_evidence(spec, [grocery, incompatible])
        assert refs == ["grocery"]
        assert grouped["segment"] == {"department": "GROCERY"}

    with pytest.raises(ValueError, match="references"):
        build_visualisation(spec, [grocery], tool_call_id="grocery",
                            tool_call_ids=["grocery", "produce"])


def test_grouped_comparison_single_query_matches_separate_series():
    from src.visualisation import get_payload
    grocery, produce, spec = comparison_evidence()
    left, right = get_payload(grocery), get_payload(produce)
    combined = tool_message({
        **left, "group_by": ["study_week", "department"],
        "segment": {"department": ["GROCERY", "PRODUCE"]},
        "total_groups": 8,
        "rows": [{**row, "department": item["segment"]["department"]}
                 for item in [left, right] for row in item["rows"]],
    }, "combined")
    combined_spec = spec.model_copy(update={
        "group_by": ["study_week", "department"],
        "segment": {"department": ["GROCERY", "PRODUCE"]},
    })
    figure = build_visualisation(combined_spec, [combined])
    assert {trace.name: len(trace.y) for trace in figure.data} == {"GROCERY": 4, "PRODUCE": 4}
    missing = tool_message({**get_payload(combined), "total_groups": 4,
                            "rows": get_payload(combined)["rows"][:4]}, "missing")
    from src.visualisation import grouped_evidence
    actual, _ = grouped_evidence(combined_spec, [missing])
    assert any("No observed groups returned for PRODUCE" in note for note in actual["notes"])
    assert "Produce" not in build_visualisation(combined_spec, [missing]).layout.title.text


def test_direct_grouped_chart_stops_graph_without_presentation_call(monkeypatch):
    """Regression: no sibling tool dependency and no second model call."""
    import asyncio
    from contextlib import asynccontextmanager
    from langchain_core.language_models.chat_models import BaseChatModel
    from langchain_core.messages import AIMessage
    from langchain_core.outputs import ChatGeneration, ChatResult
    from langchain_core.tools import StructuredTool
    from src import agent
    from src.visualisation import get_payload

    grocery, produce, _ = comparison_evidence()
    left, right = get_payload(grocery), get_payload(produce)
    args = {
        "name": "retailer_revenue",
        "group_by": ["study_week", "department"], "kind": "line",
        "filters": {"study_week": [89, 90, 91, 92]},
        "segment": {"department": ["GROCERY", "PRODUCE"]},
    }

    class ChartModel(BaseChatModel):
        calls: int = 0

        @property
        def _llm_type(self):
            return "ruda-direct-grouped-test"

        def bind_tools(self, tools, **kwargs):
            return self

        def _generate(self, messages, stop=None, run_manager=None, **kwargs):
            self.calls += 1
            assert self.calls == 1, "Standalone grouped charts require one model call."
            return ChatResult(generations=[ChatGeneration(message=AIMessage(
                content="", tool_calls=[{"name": "show_grouped_metric",
                                         "args": args, "id": "direct_group"}]
            ))])

    def show_grouped_metric(name: str, group_by: list[str], kind: str,
                            filters: dict, segment: dict) -> dict:
        """Return the recorded eight verified rows."""
        assert group_by == ["study_week", "department"]
        assert segment == args["segment"]
        return {
            **left, "group_by": group_by, "segment": segment, "filters": filters,
            "total_groups": 8, "presentation_kind": kind,
            "rows": [{**row, "department": item["segment"]["department"]}
                     for item in (left, right) for row in item["rows"]],
        }

    class Client:
        def __init__(self, *args, **kwargs):
            pass

        @asynccontextmanager
        async def session(self, name):
            yield object()

    async def load_tools(session):
        return [StructuredTool.from_function(show_grouped_metric)]

    model = ChartModel()
    monkeypatch.setattr(agent, "get_model", lambda provider: model)
    monkeypatch.setattr(agent, "MultiServerMCPClient", Client)
    monkeypatch.setattr(agent, "load_mcp_tools", load_tools)
    result = asyncio.run(agent.investigate(
        "Plot Grocery and Produce revenue trends from weeks 89 to 92 on the same chart."
    ))
    messages = result["messages"]
    assert model.calls == 1
    assert messages[-1].name == "show_grouped_metric"
    assert len([m for m in messages if m.type == "tool"]) == 1
    presentations, errors = collect_presentations(messages, messages)
    assert not errors and len(presentations) == 1
    figure = presentations[0]["output"]
    assert {trace.name: list(trace.y) for trace in figure.data} == {
        "GROCERY": [46668.12, 47733.38, 44033.43, 56043.66],
        "PRODUCE": [5643.15, 5370.57, 5261.60, 7578.92],
    }
    assert "Grocery +27.3%" in figure.layout.title.text
    assert "Produce +44.0%" in figure.layout.title.text
    assert "27.28%" in agent.get_response(result).answer
    assert "44.04%" in agent.get_response(result).answer
    assert any(m.type == "tool" and m.tool_call_id == "direct_group"
               for m in agent.prepare_history(messages))


def test_compound_request_preserves_all_verified_scopes():
    """Replay the reported mixed chart and all-department comparison."""
    from langchain_core.messages import AIMessage, HumanMessage
    from src.visualisation import get_payload
    from tests.evaluate_agent import evaluate_response, load_cases

    grocery, produce, _ = comparison_evidence()
    left, right = get_payload(grocery), get_payload(produce)
    chart = ToolMessage(name="show_grouped_metric", tool_call_id="trend", content=json.dumps({
        **left, "group_by": ["study_week", "department"],
        "segment": {"department": ["GROCERY", "PRODUCE"]},
        "total_groups": 8, "presentation_kind": "line",
        "rows": [{**row, "department": item["segment"]["department"]}
                 for item in (left, right) for row in item["rows"]],
    }))
    # The exact verified data from the all-department query in the trace.
    values = [
        ("MISC SALES TRAN", 31.786293103448276),
        ("KIOSK-GAS", 23.663891050583658),
        ("GROCERY", 20.935248412401943),
        ("MEAT", 13.378678260869565),
        ("SPIRITS", 11.52975),
        ("FLORAL", 11.214705882352941),
        ("SEAFOOD", 10.94),
        ("DRUG GM", 10.380300703774791),
        ("DELI", 10.36273148148148),
        ("COSMETICS", 9.264047619047618),
        ("SEAFOOD-PCKGD", 8.782045454545454),
        ("PRODUCE", 7.10968105065666),
        ("GARDEN CENTER", 6.99),
        ("MEAT-PCKGD", 6.760876671619613),
        ("NUTRITION", 6.255536723163842),
        ("CNTRL/STORE SUP", 6.25),
        ("RESTAURANT", 5.42),
        ("PASTRY", 4.5584432717678105),
        ("SALAD BAR", 4.20962962962963),
        ("MISC. TRANS.", 3.9570212765957447),
        ("AUTOMOTIVE", 3.74),
        ("CHEF SHOPPE", 3.6566666666666667),
        ("TRAVEL & LEISUR", 3.6333333333333336),
        ("GM MERCH EXP", 3.126666666666667),
        ("FROZEN GROCERY", 2.355),
        ("PHOTO", 2.24),
        ("COUP/STR & MFG", 2.1144444444444446),
        ("RX", 1.19),
        (None, 0),
    ]
    department_args = {
        "name": "average_basket_revenue", "group_by": ["department"],
        "filters": {"study_week": 92}, "order": "highest", "limit": 120,
    }
    payload = {
        "metric_id": "average_basket_revenue", "label": "Average Basket Revenue",
        "unit": "USD", "group_by": ["department"], "filters": {"study_week": 92},
        "segment": {}, "order": "highest", "limit": 120, "total_groups": 29,
        "rows": [{"department": department, "average_basket_revenue": value}
                 for department, value in values],
        "notes": ["Non-additive metric: do not sum group values.",
                  "Monetary values include only selected product lines within each group."],
    }
    comparison = tool_message(payload, "department_comparison")
    case = next(c for c in load_cases() if c["id"] == "EVAL_013")
    messages = [
        HumanMessage(content=case["question"]),
        AIMessage(content="", tool_calls=[
            {"name": "show_grouped_metric", "id": "trend", "args": {
                "name": "retailer_revenue", "group_by": ["study_week", "department"],
                "kind": "line", "filters": {"study_week": [89, 90, 91, 92]},
                "segment": {"department": ["GROCERY", "PRODUCE"]},
            }},
            {"name": "group_metric", "id": "department_comparison", "args": department_args},
        ]),
        chart, comparison,
        # Even this incomplete final prose cannot hide the other 27 groups.
        AIMessage(content="Grocery: $20.94. Produce: $7.11."),
    ]
    items, errors = collect_presentations(messages, messages)
    assert not errors and len(items) == 2
    trend, table = items
    assert trend["kind"] == "line"
    assert {trace.name: len(trace.y) for trace in trend["output"].data} == {
        "GROCERY": 4, "PRODUCE": 4,
    }
    assert table["kind"] == "table"
    assert table["scope"]["segment"] == {}
    assert table["scope"]["filters"] == {"study_week": 92}
    assert len(table["output"]) == 29
    assert table["output"].iloc[0]["department"] == "MISC SALES TRAN"
    assert table["output"].iloc[-1]["department"] == "Unknown"
    assert "31.79" in table["summary"]
    assert "44.04%" in trend["summary"]

    report = evaluate_response(case, {"messages": messages})
    assert report["numerical_pass"]
    assert not report["missing_tools"]
    assert not report["missing_tool_arguments"]
    assert not report["missing_presentations"]

    # A full comparison on its own still displays every row.
    assert len(collect_presentations([comparison], [comparison])[0][0]["output"]) == 29
    # A small text ranking remains text; no automatic chart/table.
    top_five = tool_message({**payload, "rows": payload["rows"][:5], "limit": 5}, "top_five")
    assert collect_presentations([top_five], [top_five]) == ([], [])
    # If the comparison was already explicitly presented, do not duplicate it.
    spec = VisualisationSpec(
        source="group_metric", kind="table", title="Average basket revenue",
        group_by=["department"], filters={"study_week": 92},
        columns=["department", "average_basket_revenue"],
    )
    explicit = ToolMessage(name="present_data", tool_call_id="table", content=json.dumps({
        "status": "success", "tool_call_id": "department_comparison",
        "visualisation": spec.model_dump(),
    }))
    items, errors = collect_presentations([chart, comparison, explicit],
                                          [chart, comparison, explicit])
    assert not errors and len(items) == 2
