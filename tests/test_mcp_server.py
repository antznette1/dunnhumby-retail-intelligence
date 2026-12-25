"""Verify MCP tool discovery and execution over STDIO."""

import asyncio
import sys
import pytest

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client
from langchain_mcp_adapters.tools import load_mcp_tools

from src.visualisation import collect_presentations, get_payload

TOOLS = {
    "list_metrics", "get_metric_definition", "calculate_metric", "calculate_metrics",
    "get_business_context", "get_weekly_metrics", "detect_revenue_anomalies",
    "decompose_revenue_change", "analyse_department_contributions",
    "analyse_customer_segments", "show_kpis", "group_metric", "show_grouped_metric",
}


async def verify_server():
    server = StdioServerParameters(command=sys.executable, args=["-m", "src.mcp_server"])
    async with stdio_client(server) as (reader, writer):
        async with ClientSession(reader, writer) as session:
            await session.initialize()
            tools = await session.list_tools()
            assert {tool.name for tool in tools.tools} == TOOLS
            calculate = next(tool for tool in tools.tools if tool.name == "calculate_metrics")
            names = calculate.inputSchema["properties"]["names"]
            assert names["minItems"] == 1
            assert names["maxItems"] == 6


def test_mcp_discovery():
    asyncio.run(verify_server())


@pytest.mark.warehouse
def test_mcp_comparative_kpis():
    async def verify():
        server = StdioServerParameters(command=sys.executable, args=["-m", "src.mcp_server"])
        async with stdio_client(server) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                # Use the same adapter and payload reader as the application.
                # MCP may return either structured content or JSON text blocks.
                tools = await load_mcp_tools(session)
                tool = next(t for t in tools if t.name == "show_kpis")
                result = await tool.ainvoke({
                    "name": "show_kpis",
                    "args": {
                        "filters": {"study_week": 92, "department": "Grocery"},
                        "baseline_filters": {"study_week": 91, "department": "GROCERY"},
                    },
                    "id": "mcp_kpi_test",
                    "type": "tool_call",
                })
                assert result.status == "success", result.content
                payload = get_payload(result)
                assert payload["segment"] == {"department": "GROCERY"}
                records = payload["metrics"]
                actual = {(r["filters"]["study_week"], r["metric_id"]): float(r["value"])
                          for r in records}
                assert actual[92, "retailer_revenue"] == pytest.approx(56043.66)
                assert actual[91, "retailer_revenue"] == pytest.approx(44033.43)
                assert actual[92, "active_households"] == 1331
                assert actual[91, "total_baskets"] == 2267
                presentations, errors = collect_presentations([result], [result])
                assert not errors
                assert len(presentations) == 1
                assert [card["change_pct"] for card in presentations[0]["output"]] == pytest.approx(
                    [27.28, 6.91, 18.09, 7.78], abs=0.01, rel=0
                )
    asyncio.run(verify())


@pytest.mark.warehouse
def test_mcp_grouped_metric():
    async def verify():
        server = StdioServerParameters(command=sys.executable, args=["-m", "src.mcp_server"])
        async with stdio_client(server) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                tool = next(t for t in tools if t.name == "group_metric")
                result = await tool.ainvoke({
                    "name": "group_metric",
                    "args": {"name": "retailer_revenue", "group_by": ["department"],
                             "order": "highest", "limit": 5},
                    "id": "mcp_group_test",
                    "type": "tool_call",
                })
                assert result.status == "success", result.content
                data = get_payload(result)
                assert data["total_groups"] == 44
                assert len(data["rows"]) == 5
                assert data["rows"][0] == {
                    "department": "GROCERY", "retailer_revenue": "4093814.14",
                }
                assert "sql" not in data and "parameters" not in data

    asyncio.run(verify())

@pytest.mark.warehouse
def test_mcp_direct_grouped_chart():
    """Validate the live warehouse result through the same MCP adapter as RUDA."""
    async def verify():
        server = StdioServerParameters(command=sys.executable, args=["-m", "src.mcp_server"])
        async with stdio_client(server) as (reader, writer):
            async with ClientSession(reader, writer) as session:
                await session.initialize()
                tools = await load_mcp_tools(session)
                tool = next(t for t in tools if t.name == "show_grouped_metric")
                result = await tool.ainvoke({
                    "name": "show_grouped_metric",
                    "args": {
                        "name": "retailer_revenue",
                        "group_by": ["study_week", "department"],
                        "kind": "line",
                        "filters": {"study_week": [89, 90, 91, 92]},
                        "segment": {"department": ["GROCERY", "PRODUCE"]},
                    },
                    "id": "mcp_direct_chart",
                    "type": "tool_call",
                })
                assert result.status == "success", result.content
                data = get_payload(result)
                assert data["total_groups"] == 8
                presentations, errors = collect_presentations([result], [result])
                assert not errors and len(presentations) == 1
                assert {trace.name: list(trace.y)
                        for trace in presentations[0]["output"].data} == {
                    "GROCERY": [46668.12, 47733.38, 44033.43, 56043.66],
                    "PRODUCE": [5643.15, 5370.57, 5261.60, 7578.92],
                }
                assert "27.28%" in presentations[0]["summary"]
                assert "44.04%" in presentations[0]["summary"]
    asyncio.run(verify())



def test_weekly_metrics_uses_calendar_defaults(monkeypatch):
    import pandas as pd
    from src import mcp_server

    calls = []

    def weekly(start_week, end_week):
        calls.append((start_week, end_week))
        return pd.DataFrame([{"study_week": start_week}])

    monkeypatch.setattr(mcp_server.diagnostics, "get_weekly_metrics", weekly)
    assert mcp_server.get_weekly_metrics() == [{"study_week": 1}]
    assert mcp_server.get_weekly_metrics(start_week=89) == [{"study_week": 89}]
    assert calls == [(1, 102), (89, 102)]
