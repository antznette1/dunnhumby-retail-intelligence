"""Reduce model-facing tool results without discarding analytical evidence."""

import json
from decimal import Decimal, InvalidOperation

MAX_INLINE_WEEKS = 12


def encode(data):
    """Serialise structured analytical evidence without formatting overhead."""
    return json.dumps(data, separators=(",", ":"), default=str)


def weekly_summary(rows):
    """Summarise a long weekly series using only the returned observations."""
    if not isinstance(rows, list) or len(rows) <= MAX_INLINE_WEEKS:
        return None

    # Never invent missing coverage, revenue or week labels.
    if not all(
        isinstance(row, dict)
        and type(row.get("study_week")) is int
        and type(row.get("is_partial_week")) is bool
        and row.get("revenue") is not None
        for row in rows
    ):
        return None

    ordered = sorted(rows, key=lambda row: row["study_week"])
    weeks = [row["study_week"] for row in ordered]
    if len(set(weeks)) != len(weeks):
        return None

    try:
        revenues = [Decimal(str(row["revenue"])) for row in ordered]
        if not all(value.is_finite() for value in revenues):
            return None
        total = sum(revenues).quantize(Decimal("0.01"))
    except (InvalidOperation, ValueError, TypeError):
        return None

    complete = [
        (row, revenue) for row, revenue in zip(ordered, revenues)
        if not row["is_partial_week"]
    ]
    return {
        "model_view": "weekly_summary",
        "start_week": weeks[0],
        "end_week": weeks[-1],
        "observed_weeks": len(weeks),
        "partial_weeks": [
            row["study_week"] for row in ordered if row["is_partial_week"]
        ],
        "missing_weeks": sorted(set(range(weeks[0], weeks[-1] + 1)) - set(weeks)),
        "retailer_revenue": str(total),
        "currency": "USD",
        "first_observed_week": ordered[0],
        "last_observed_week": ordered[-1],
        "highest_fully_observed_week": (
            max(complete, key=lambda pair: pair[1])[0] if complete else None
        ),
        "lowest_fully_observed_week": (
            min(complete, key=lambda pair: pair[1])[0] if complete else None
        ),
        "available_fields": list(ordered[0]),
        "record_count": len(ordered),
        "notes": [
            "Retailer revenue sums the returned weeks, including partial weeks.",
            "Fully observed does not imply comparable; early weeks include ramp-up.",
            "Do not sum weekly distinct households or average weekly averages.",
            "All weekly records are retained for charts, tables and audit.",
            "For additional exact weekly values, narrow the period or request detail=records.",
        ],
    }


def model_payload(name, data, *, weekly_records=False):
    """Return a compact view and identify whether records were summarised."""
    if name == "get_weekly_metrics" and not weekly_records:
        summary = weekly_summary(data)
        if summary is not None:
            return summary, "weekly_summary"

    if name == "get_business_context" and isinstance(data, dict) and "rules" in data:
        # Rule instructions already exist verbatim in the system prompt.
        return {
            **{key: value for key, value in data.items() if key != "rules"},
            "rules": [
                {key: rule[key] for key in ("id", "title", "severity") if key in rule}
                for rule in data["rules"]
            ],
            "rule_instructions": "Already supplied in the system prompt.",
        }, "business_context"

    return data, "compact_json"


def compact_tool_message(message, *, weekly_records=False):
    """Keep complete evidence in the artifact and send only the chosen view."""
    from src.visualisation import get_payload

    try:
        data = get_payload(message)
        view, mode = model_payload(message.name, data, weekly_records=weekly_records)
        full_json = encode(data)
        content = encode(view)
    except (ValueError, TypeError, KeyError, InvalidOperation):
        # Failed or unexpected results must remain visible, not be summarised.
        return message

    artifact = dict(message.artifact or {})
    if artifact.get("structured_content") is None:
        artifact["structured_content"] = data
    artifact["ruda_context"] = {
        "mode": mode,
        "full_payload_chars": len(full_json),
        "model_payload_chars": len(content),
    }
    return message.model_copy(update={"content": content, "artifact": artifact})
