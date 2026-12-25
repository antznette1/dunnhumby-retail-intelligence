"""Render presentations from verified analytical tool results."""

import json
from decimal import Decimal, InvalidOperation
from typing import Literal

import pandas as pd
import plotly.express as px
from langchain.tools import tool, ToolRuntime
from langchain_core.messages import ToolMessage
from pydantic import BaseModel, Field

from src.scopes import normalise_segment, same_scope


MAX_CHART_ROWS = 500
MAX_KPIS = 6
MAX_INLINE_GROUPS = 5

CHART_TYPES = {
    "line": px.line,
    "bar": px.bar,
    "scatter": px.scatter,
}

FIELD_LABELS = {
    "study_week": "Study week",
    "revenue": "Retailer revenue (USD)",
    "total_revenue": "Retailer revenue (USD)",
    "baseline_revenue": "Baseline revenue (USD)",
    "target_revenue": "Target revenue (USD)",
    "revenue_change": "Revenue change (USD)",
    "contribution": "Revenue contribution (USD)",
    "contribution_pct": "Revenue contribution (%)",
    "growth_pct": "Revenue growth (%)",
    "average_basket_revenue": "Average basket revenue (USD)",
    "median_revenue": "Median household revenue (USD)",
    "median_basket_revenue": "Median basket revenue (USD)",
    "revenue_pct": "Revenue share (%)",
    "household_pct": "Household share (%)",
    "median_recency": "Median recency (days)",
    "median_frequency": "Median baskets",
}

METRIC_TOOLS = {"calculate_metric", "calculate_metrics", "show_kpis"}
GROUPED_TOOLS = {"group_metric", "show_grouped_metric"}

DEFAULT_DATA_KEYS = {
    "get_weekly_metrics": None,
    "group_metric": "rows",
    "show_grouped_metric": "rows",
    "calculate_metrics": "metrics",
    "show_kpis": "metrics",
    "analyse_customer_segments": "segments",
    "analyse_department_contributions": "departments",
    "decompose_revenue_change": "contributions",
}


class VisualisationSpec(BaseModel):
    """Describe a presentation using analytical evidence."""

    source: str
    kind: Literal["kpi", "table", "line", "bar", "scatter"]
    title: str = Field(max_length=150)
    data_key: str | None = None
    x: str | None = None
    y: list[str] = Field(default_factory=list)
    columns: list[str] = Field(default_factory=list)
    metrics: list[str] = Field(default_factory=list)
    filters: dict = Field(default_factory=dict)
    segment: dict = Field(default_factory=dict)
    baseline_filters: dict | None = None
    group_by: list[str] = Field(default_factory=list)
    combine_series: bool = Field(
        default=True, description="For weekly department lines, combine compatible "
        "results from this turn. False when separate charts are requested."
    )


def get_payload(message):
    """Normalise structured and JSON-encoded MCP responses."""

    if message.status != "success":
        raise ValueError("Analytical tool execution failed.")

    data = (message.artifact or {}).get("structured_content")

    if data is None:
        content = message.content

        if isinstance(content, str):
            data = json.loads(content)

        elif isinstance(content, list):
            records = [
                json.loads(block["text"])
                for block in content
                if isinstance(block, dict)
                and block.get("type") == "text"
            ]

            if not records:
                raise ValueError("Analytical content is unavailable.")

            data = records[0] if len(records) == 1 else records

        else:
            raise ValueError("Unsupported analytical response.")

    if isinstance(data, dict) and "result" in data:
        data = data["result"]

    if isinstance(data, dict) and data.get("status") == "error":
        raise ValueError(data.get("message", "Analytical response contains an error."))

    return data


def resolve_source(spec, messages, tool_call_id=None):
    """Resolve the latest successful matching analytical result."""

    for message in reversed(messages):
        if (
            isinstance(message, ToolMessage)
            and message.status == "success"
            and message.name == spec.source
            and (
                tool_call_id is None
                or message.tool_call_id == tool_call_id
            )
        ):
            if spec.source in GROUPED_TOOLS:
                try:
                    data = get_payload(message)
                    if not (
                        spec.group_by == data["group_by"]
                        and same_scope(spec.filters, data["filters"])
                        and same_scope(normalise_segment(spec.segment), data["segment"])
                        and (data["metric_id"] in (spec.y if spec.kind != "table" else
                                                 spec.columns or [data["metric_id"]]))
                    ):
                        continue
                except (ValueError, KeyError, TypeError):
                    continue
            return message

    raise ValueError("Referenced analytical evidence is unavailable.")


def grouped_evidence(spec, messages, tool_call_id=None, tool_call_ids=None):
    """Bind a grouped chart to its exact evidence, including compatible series.

    A single query grouped by week and department is preferred. If the agent
    retrieves departments separately in the same turn, retain each department
    as a separate series. Never sum, merge historical turns or infer zeroes.
    """
    anchor = resolve_source(spec, messages, tool_call_id)
    data = get_payload(anchor)
    anchor_id = anchor.tool_call_id
    refs = [anchor_id]
    segment = data["segment"]
    department = segment.get("department")

    # Rebuilding a stored presentation must use precisely its recorded IDs.
    # With no recorded IDs, only the current turn is eligible for composition.
    can_combine = (
        spec.kind == "line" and spec.x == "study_week" and spec.combine_series
        and data["group_by"] == ["study_week"] and isinstance(department, str)
        and data["order"] == "dimension" and data["limit"] is None
        and data["total_groups"] == len(data["rows"])
        and bool(data["rows"])
    )
    if can_combine and (tool_call_ids is not None or tool_call_id is None):
        start = max((i for i, message in enumerate(messages)
                     if message.type == "human"), default=0)
        turn = messages[start:]
        candidates = (
            [m for m in messages if isinstance(m, ToolMessage)
             and m.tool_call_id in tool_call_ids]
            if tool_call_ids is not None else turn
        )
        # An anchor from history on its own cannot acquire unrelated new data.
        if tool_call_ids is not None or any(
            isinstance(m, ToolMessage) and m.tool_call_id == anchor_id for m in turn
        ):
            series = {department: (anchor_id, data)}
            weeks = {row["study_week"] for row in data["rows"]}
            common_segment = {k: v for k, v in segment.items() if k != "department"}
            for message in reversed(candidates):
                if not isinstance(message, ToolMessage) or message.name != "group_metric":
                    continue
                if message.tool_call_id == anchor_id or message.status != "success":
                    continue
                try:
                    other = get_payload(message)
                    category = other["segment"].get("department")
                    if not (
                        isinstance(category, str) and category not in series
                        and other["metric_id"] == data["metric_id"]
                        and other["unit"] == data["unit"]
                        and other["group_by"] == data["group_by"]
                        and same_scope(other["filters"], data["filters"])
                        and same_scope({k: v for k, v in other["segment"].items()
                                        if k != "department"}, common_segment)
                        and other["order"] == "dimension" and other["limit"] is None
                        and other["total_groups"] == len(other["rows"])
                        and {row["study_week"] for row in other["rows"]} == weeks
                    ):
                        continue
                except (ValueError, TypeError, KeyError):
                    continue
                series[category] = (message.tool_call_id, other)

            if len(series) > 1:
                refs = [call_id for call_id, _ in series.values()]
                rows = [
                    {**row, "department": name}
                    for name, (_, payload) in series.items()
                    for row in payload["rows"]
                ]
                data = {
                    **data, "group_by": ["study_week", "department"],
                    "segment": {**common_segment, "department": list(series)},
                    "rows": rows, "total_groups": len(rows),
                    "notes": list(dict.fromkeys(
                        note for _, payload in series.values() for note in payload["notes"]
                    )),
                }
    if tool_call_ids is not None and (
        len(tool_call_ids) != len(set(tool_call_ids)) or set(tool_call_ids) != set(refs)
    ):
        raise ValueError("Grouped presentation evidence references do not match.")
    requested = data["segment"].get("department")
    if "department" in data["group_by"] and isinstance(requested, list):
        observed = {row["department"] for row in data["rows"]}
        missing = sorted(set(requested) - observed)
        if missing:
            data = {**data, "notes": [*data["notes"],
                    f"No observed groups returned for {', '.join(missing)}."]}
    return data, refs


def grouped_description(data, spec):
    """Use verified scope for grouped titles; calculate safe weekly insight."""
    metric = data["metric_id"]
    dimension = " and ".join(field.replace("_", " ") for field in data["group_by"])
    department = data["segment"].get("department")
    scope_label = ""
    if "department" in data["group_by"]:
        observed = sorted({row["department"] for row in data["rows"]
                           if row.get("department") is not None})
        if 0 < len(observed) <= 3:
            scope_label = " and ".join(value.title() for value in observed) + " "
    elif isinstance(department, str):
        scope_label = department.title() + " "
    elif isinstance(department, list) and 0 < len(department) <= 3:
        scope_label = " and ".join(value.title() for value in department) + " "
    title = f"{scope_label}{data['label'].lower()} by {dimension}"
    weeks = data["filters"].get("study_week")
    if isinstance(weeks, int):
        title += f" (week {weeks})"
    elif isinstance(weeks, list) and len(weeks) == 1:
        title += f" (week {weeks[0]})"
    title = title[0].upper() + title[1:]
    summary = ""
    if (spec.kind in {"table", "bar"} and data["order"] in {"highest", "lowest"}
            and len(data["group_by"]) == 1 and data["rows"]):
        rows = [row for row in data["rows"] if row.get(metric) is not None]
        if rows:
            first = rows[0]
            value = Decimal(str(first[metric]))
            if value.is_finite():
                label = first[data["group_by"][0]]
                formatted = (f"${value:,.2f}" if data["unit"] == "USD"
                             else f"{value:,.2f} {data['unit']}")
                direction = "Highest" if data["order"] == "highest" else "Lowest"
                summary = f"{direction} observed {data['label'].lower()}: {label if label is not None else 'Unknown'} ({formatted})."
    # A weekly movement headline must compare consecutive complete weeks,
    # with no day restriction. No causal or performance judgment is implied.
    if not (
        spec.kind == "line" and spec.x == "study_week"
        and metric == "retailer_revenue" and "study_day" not in data["filters"]
        and set(data["group_by"]) in ({"study_week"}, {"study_week", "department"})
        and data["limit"] is None and data["total_groups"] == len(data["rows"])
    ):
        return title[:150], summary
    series = {}
    for row in data["rows"]:
        default_name = department if isinstance(department, str) else (
            "Selected scope" if data["segment"] or any(
                key != "study_week" for key in data["filters"]
            ) else "Retailer"
        )
        name = row.get("department", default_name)
        if name is None or row.get(metric) is None:
            return title[:150], summary
        values = series.setdefault(str(name).title(), {})
        week = row["study_week"]
        if week in values:
            return title[:150], summary
        values[week] = row[metric]
    if not 1 <= len(series) <= 3:
        return title[:150], summary
    # Use the latest displayed week, not an earlier full week that could
    # conceal an incomplete latest observation.
    weeks = {row["study_week"] for row in data["rows"]}
    if not weeks:
        return title[:150], summary
    week = max(weeks)
    if not 20 <= week <= 101 or any(
        week not in values or week - 1 not in values for values in series.values()
    ):
        return title[:150], summary
    changes = []
    for name, values in series.items():
        previous, target = values[week - 1], values[week]
        change = percentage_change(target, previous)
        if change is None:
            return title[:150], summary
        delta = Decimal(str(target)) - Decimal(str(previous))
        changes.append((name, change, delta))
    title = f"Week {week} revenue: " + ", ".join(
        f"{name} {change:+.1f}%" for name, change, _ in changes
    )
    summary = f"Compared with week {week - 1}, " + "; ".join(
        f"{name} revenue changed by {change:+.2f}% ({'+' if delta >= 0 else '-'}${abs(delta):,.2f})"
        for name, change, delta in changes
    ) + "."
    return title[:150], summary


def extract_data(message, data_key=None):
    """Convert analytical payloads into presentation records."""

    data = get_payload(message)
    # Tools with a fixed response schema own their collection selection.
    # A model may mistakenly provide a metric column as the collection key.
    data_key = DEFAULT_DATA_KEYS.get(message.name, data_key)

    # Normalise LMDI driver amounts and percentages into records.
    if (
        message.name == "decompose_revenue_change"
        and data_key == "contributions"
    ):
        percentages = data["contribution_pct"]

        data = [
            {
                "driver": driver.replace("_", " ").capitalize(),
                "contribution": value,
                "contribution_pct": percentages[driver],
            }
            for driver, value in data["contributions"].items()
        ]

    elif data_key:
        if not isinstance(data, dict) or data_key not in data:
            raise ValueError("Requested data collection is unavailable.")

        data = data[data_key]

    return records_frame(data)


def records_frame(data):
    """Validate structured rows before constructing a presentation."""
    if isinstance(data, dict):
        data = [data]

    if not isinstance(data, list) or not all(
        isinstance(row, dict) for row in data
    ):
        raise ValueError("Expected structured analytical records.")

    frame = pd.DataFrame(data)

    if frame.empty or len(frame) > MAX_CHART_ROWS:
        raise ValueError("Unsupported presentation data size.")

    return frame


def resolve_metrics(spec, messages, tool_call_ids=None):
    """Resolve exact metric and scope pairs for each requested period."""

    if spec.source not in METRIC_TOOLS:
        raise ValueError("KPI cards require governed metric results.")

    if not 1 <= len(spec.metrics) <= MAX_KPIS:
        raise ValueError("Select between one and six KPI metrics.")

    if len(spec.metrics) != len(set(spec.metrics)):
        raise ValueError("KPI metrics must be distinct.")

    scopes = [spec.filters]
    if spec.baseline_filters is not None:
        if same_scope(spec.baseline_filters, spec.filters):
            raise ValueError("Comparison periods must differ.")
        scopes.append(spec.baseline_filters)

    selected = {}
    for message in reversed(messages):
        if (
            not isinstance(message, ToolMessage)
            or message.name not in METRIC_TOOLS
            or message.status != "success"
            or (tool_call_ids is not None
                and message.tool_call_id not in tool_call_ids)
        ):
            continue

        try:
            data = get_payload(message)
        except (ValueError, TypeError, KeyError):
            continue

        if not isinstance(data, dict):
            continue

        records = data.get("metrics", []) if message.name != "calculate_metric" else [data]
        if not isinstance(records, list):
            continue

        for record in records:
            if not isinstance(record, dict):
                continue
            metric = record.get("metric_id")
            if metric not in spec.metrics or not same_scope(
                normalise_segment(record.get("segment")), normalise_segment(spec.segment)
            ):
                continue
            for index, filters in enumerate(scopes):
                if same_scope(record.get("filters"), filters):
                    selected.setdefault((index, metric), (message.tool_call_id, record))

    keys = [(index, metric) for index in range(len(scopes))
            for metric in spec.metrics]
    if any(key not in selected for key in keys):
        raise ValueError("Required KPI evidence is unavailable for the requested scope.")

    sources = [selected[key] for key in keys]
    if tool_call_ids is not None and (
        len(tool_call_ids) != len(set(tool_call_ids))
        or set(tool_call_ids) != {call_id for call_id, _ in sources}
    ):
        raise ValueError("KPI evidence references do not match.")

    return sources


def percentage_change(value, baseline):
    """Calculate relative change for a positive, finite baseline."""

    if value is None or baseline is None:
        return None

    current, previous = Decimal(str(value)), Decimal(str(baseline))
    if not current.is_finite() or not previous.is_finite():
        raise ValueError("KPI values must be finite.")

    return float((current - previous) / previous * 100) if previous > 0 else None


def build_kpis(spec, messages, tool_call_ids=None):
    """Build KPI cards and optional comparisons from verified evidence."""

    payloads = [data for _, data in
                resolve_metrics(spec, messages, tool_call_ids)]
    count = len(spec.metrics)
    cards = []

    for index, data in enumerate(payloads[:count]):
        card = {key: data[key] for key in (
            "metric_id", "label", "value", "unit", "filters", "segment"
        )}

        if spec.baseline_filters is not None:
            baseline = payloads[count + index]
            if data["unit"] != baseline["unit"]:
                raise ValueError("Comparison units must match.")

            card.update(
                baseline_value=baseline["value"],
                baseline_filters=baseline["filters"],
                change_pct=percentage_change(data["value"], baseline["value"]),
            )

        cards.append(card)

    return cards


def build_visualisation(
    spec,
    messages,
    tool_call_id=None,
    tool_call_ids=None,
    validate_only=False,
):
    """Validate evidence, rendering Plotly only when the user needs it."""

    if spec.kind == "kpi":
        return build_kpis(spec, messages, tool_call_ids)

    grouped = None
    if spec.source in GROUPED_TOOLS:
        grouped, _ = grouped_evidence(spec, messages, tool_call_id, tool_call_ids)
        frame = records_frame(grouped["rows"])
    else:
        source = resolve_source(spec, messages, tool_call_id)
        frame = extract_data(source, spec.data_key)

    if spec.kind == "table":
        columns = spec.columns or list(frame.columns)

        if not set(columns).issubset(frame.columns):
            raise ValueError("Invalid table columns.")
        if grouped and not set([*grouped["group_by"], grouped["metric_id"]]).issubset(columns):
            raise ValueError("Grouped tables must retain all dimensions and the metric.")

        return frame[columns]

    if not spec.x or not spec.y:
        raise ValueError("Charts require x and y fields.")

    fields = [spec.x, *spec.y]

    if not set(fields).issubset(frame.columns):
        raise ValueError("Invalid chart fields.")

    if len(fields) != len(set(fields)):
        raise ValueError("Chart fields must be distinct.")

    # Reject multi-series charts with incompatible units (USD, %, counts, days).
    units = {
        "revenue": "USD", "total_revenue": "USD", "baseline_revenue": "USD",
        "target_revenue": "USD", "revenue_change": "USD", "contribution": "USD",
        "average_basket_revenue": "USD", "median_revenue": "USD",
        "median_basket_revenue": "USD", "contribution_pct": "%", "growth_pct": "%",
        "revenue_pct": "%", "household_pct": "%", "median_recency": "days",
        "households": "households", "active_households": "households",
        "baskets": "baskets", "median_frequency": "baskets",
        "baskets_per_household": "baskets/household", "observed_days": "days",
    }
    if len(spec.y) > 1 and len({units.get(field, field) for field in spec.y}) > 1:
        raise ValueError("Chart series must use compatible units.")

    color = None
    if grouped:
        if spec.x not in grouped["group_by"] or spec.y != [grouped["metric_id"]]:
            raise ValueError("Grouped charts must use a grouping dimension and its metric.")
        color = next((field for field in grouped["group_by"] if field != spec.x), None)
        if color:
            fields.append(color)

    frame = frame[fields].copy()

    if grouped:
        # Render missing category labels rather than dropping their rows.
        if spec.kind != "scatter" and spec.x != "study_week":
            frame[spec.x] = frame[spec.x].astype("string").fillna("(Missing)")
        if color:
            frame[color] = frame[color].astype("string").fillna("(Missing)")

    for column in spec.y:
        frame[column] = pd.to_numeric(frame[column], errors="raise")

    if spec.kind == "scatter":
        frame[spec.x] = pd.to_numeric(frame[spec.x], errors="raise")

    if spec.kind == "line":
        frame = frame.sort_values(spec.x)

    if validate_only:
        return frame

    labels = {
        column: FIELD_LABELS.get(column, column.replace("_", " ").capitalize())
        for column in fields
    }
    if grouped:
        labels[grouped["metric_id"]] = f"{grouped['label']} ({grouped['unit']})"

    figure = CHART_TYPES[spec.kind](
        frame,
        x=spec.x,
        y=spec.y[0] if len(spec.y) == 1 else spec.y,
        title=grouped_description(grouped, spec)[0] if grouped else spec.title,
        template="plotly_white",
        labels=labels,
        color=color,
    )

    if spec.x == "study_week":
        figure.update_xaxes(
            tickformat="d",
            dtick=max(1, len(frame) // 12),
        )

    if spec.kind == "line":
        figure.update_traces(mode="lines+markers")

    if spec.kind == "bar":
        figure.update_layout(barmode="group")

    return figure


@tool
def present_data(
    spec: VisualisationSpec,
    runtime: ToolRuntime,
) -> dict:
    """Present verified analytical evidence.

    KPI: calculate_metrics (preferred) or calculate_metric, with registered
    metric IDs, exact filters and segment.
    Use empty dictionaries for unfiltered metrics. For comparisons, supply
    baseline_filters and retrieve matching metrics for both scopes.
    Weekly: study_week and available weekly metric fields.
    LMDI: driver, contribution or contribution_pct.
    Departments: department, revenue_change or contribution_pct.
    Segments: segment and available segment profile fields.
    For group_metric, set group_by, filters and segment exactly as returned.
    Use a dimension for x and the metric ID for y. A second dimension becomes
    the colour series automatically. For separate weekly department charts,
    set combine_series=False. Grouped tables retain all dimensions.

    Nested collections are selected automatically.
    Never supply invented numerical values.
    """

    messages = runtime.state["messages"]
    metadata = {}

    try:
        if spec.kind == "kpi":
            sources = resolve_metrics(spec, messages)
            references = {
                "tool_call_ids": list(dict.fromkeys(
                    call_id for call_id, _ in sources
                ))
            }
        elif spec.source in GROUPED_TOOLS:
            grouped, refs = grouped_evidence(spec, messages)
            # Anchor retains the selected scope; all additional source IDs
            # are recorded for exact reconstruction and auditing.
            references = {"tool_call_id": refs[0], "tool_call_ids": refs}
            title, summary = grouped_description(grouped, spec)
            spec = spec.model_copy(update={"title": title})
            metadata = {
                "summary": summary,
                "displayed_scope": {
                    key: grouped[key] for key in ("group_by", "filters", "segment")
                },
            }
        else:
            source = resolve_source(spec, messages)
            references = {"tool_call_id": source.tool_call_id}

        build_visualisation(spec, messages, validate_only=True, **references)

    except (ValueError, TypeError, KeyError, InvalidOperation) as error:
        return {
            "status": "error",
            "message": str(error),
        }

    return {
        "status": "success",
        **references,
        **metadata,
        "visualisation": spec.model_dump(),
    }

def direct_kpi_presentation(message):
    """Reconstruct a standalone card group from its exact MCP result."""
    data = get_payload(message)
    filters = data["filters"]
    baseline = data["baseline_filters"]
    segment = data["segment"]
    title = "Historical retail performance"
    label = "Retail"
    if segment:
        if isinstance(segment.get("department"), str) and len(segment) == 1:
            label = segment["department"].title()
        else:
            label = "Selected segment"
        title = f"{label} performance"
    if baseline is not None:
        title = f"{label} performance comparison"
    spec = VisualisationSpec(
        source="show_kpis", kind="kpi", title=title[:150],
        metrics=data["metric_ids"], filters=filters,
        segment=segment, baseline_filters=baseline,
    )
    cards = build_kpis(spec, [message], [message.tool_call_id])
    # A comparison headline adds insight without another model call.
    revenue = next((card for card in cards if card["metric_id"] == "retailer_revenue"), None)
    if data.get("partial_comparison"):
        title = f"{label} comparison includes a partial week"
    elif revenue is not None and revenue.get("change_pct") is not None:
        change = revenue["change_pct"]
        if change == 0:
            title = f"{label} revenue unchanged"
        else:
            direction = "increased" if change > 0 else "decreased"
            title = f"{label} revenue {direction} {abs(change):.1f}%"
    return {
        "title": title[:150],
        "kind": "kpi",
        "output": cards,
        "notes": data.get("notes", []),
    }


def grouped_presentation_notes(data):
    """Describe the actual scope without relying on a model-generated title."""
    scope = ", ".join(
        f"{key.replace('_', ' ')}: {value}"
        for mapping in (data["filters"], data["segment"])
        for key, value in mapping.items()
    )
    return ([f"Scope: {scope}."] if scope else []) + data["notes"]


def direct_grouped_presentation(message, kind=None):
    """Build a presentation from exactly one verified grouped result."""
    data = get_payload(message)
    dimensions = data["group_by"]
    metric = data["metric_id"]
    spec = VisualisationSpec(
        source=message.name, kind=kind or data["presentation_kind"],
        title=data["label"], group_by=dimensions, filters=data["filters"],
        segment=data["segment"],
        x="study_week" if "study_week" in dimensions else dimensions[0],
        y=[metric], columns=[*dimensions, metric], combine_series=False,
    )
    grouped, _ = grouped_evidence(spec, [message], message.tool_call_id)
    title, summary = grouped_description(grouped, spec)
    output = build_visualisation(spec, [message], tool_call_id=message.tool_call_id)
    if spec.kind == "table":
        output = output.copy()
        for dimension in dimensions:
            if dimension != "study_week":
                output[dimension] = output[dimension].astype("string").fillna("Unknown")
        output[metric] = pd.to_numeric(output[metric], errors="raise")
    return {
        "title": title, "kind": spec.kind, "output": output, "summary": summary,
        "notes": grouped_presentation_notes(grouped),
        "tool_call_ids": [message.tool_call_id],
        "scope": {key: grouped[key] for key in
                  ("metric_id", "group_by", "filters", "segment", "unit", "total_groups")},
        "row_count": len(grouped["rows"]),
    }


def collect_presentations(current_turn, messages):
    """Assemble verified results independently of the model's final prose.

    Explicit presentations take priority. Unpresented grouped results are
    displayed as tables when they are too large for short prose, or when
    another result has its own presentation in the same turn. A simple
    top-five text ranking stays a text answer. Never infer scope from prose.
    """
    presentations, errors = [], []
    covered = set()
    for message in current_turn:
        if message.type != "tool" or message.name not in {"show_kpis", "show_grouped_metric", "present_data"}:
            continue
        try:
            if message.name == "show_kpis":
                presentation = direct_kpi_presentation(message)
                presentation["tool_call_ids"] = [message.tool_call_id]
            elif message.name == "show_grouped_metric":
                presentation = direct_grouped_presentation(message)
            else:
                result = get_payload(message)
                if result.get("status") != "success":
                    raise ValueError("Presentation validation failed.")
                spec = VisualisationSpec.model_validate(result["visualisation"])
                output = build_visualisation(
                    spec, messages, tool_call_id=result.get("tool_call_id"),
                    tool_call_ids=result.get("tool_call_ids"),
                )
                refs = result.get("tool_call_ids") or [result.get("tool_call_id")]
                presentation = {"title": spec.title, "kind": spec.kind, "output": output,
                                "tool_call_ids": refs}
                if spec.source in GROUPED_TOOLS:
                    grouped, _ = grouped_evidence(
                        spec, messages, result["tool_call_id"], result.get("tool_call_ids")
                    )
                    title, summary = grouped_description(grouped, spec)
                    presentation.update(title=title, summary=summary,
                                        scope={key: grouped[key] for key in
                                               ("metric_id", "group_by", "filters", "segment", "unit", "total_groups")},
                                        row_count=len(grouped["rows"]))
                    presentation["notes"] = grouped_presentation_notes(grouped)
            presentations.append(presentation)
            covered.update(presentation["tool_call_ids"])
        except (ValueError, TypeError, KeyError, InvalidOperation) as error:
            errors.append(f"Presentation unavailable: {error}")

    # A compound request may mix direct charts with ordinary grouped queries.
    # Preserve those result sets even if the final answer mentions only part
    # of them. Match by call ID, not by category names shared across tasks.
    has_explicit_presentation = bool(presentations)
    for message in current_turn:
        if (
            message.type != "tool" or message.name != "group_metric"
            or message.tool_call_id in covered or message.status != "success"
        ):
            continue
        try:
            data = get_payload(message)
            if not data["rows"]:
                continue
            if has_explicit_presentation or len(data["rows"]) > MAX_INLINE_GROUPS:
                presentations.append(direct_grouped_presentation(message, kind="table"))
                covered.add(message.tool_call_id)
        except (ValueError, TypeError, KeyError, InvalidOperation) as error:
            errors.append(f"Grouped results unavailable: {error}")
    return presentations, errors
