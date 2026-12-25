"""Streamlit application for Dunnhumby Retail Intelligence."""

import asyncio
import logging
import json
from threading import Thread
from time import perf_counter

import pandas as pd
import streamlit as st

from src.agent import current_turn, get_response, investigate, prepare_history
from src.llm import summarise_usage
from src.semantic_engine import SemanticEngine
from src.visualisation import (
    collect_presentations,
    get_payload,
)


INVESTIGATION_TIMEOUT = 120

st.set_page_config(
    page_title="RUDA the Analyst",
    page_icon="📊",
    layout="wide",
)


@st.cache_resource
def get_event_loop():
    """Maintain an event loop across Streamlit reruns."""

    loop = asyncio.new_event_loop()
    Thread(target=loop.run_forever, daemon=True).start()
    return loop


@st.cache_data
def load_catalogue():
    """Retrieve governed metric definitions."""

    return SemanticEngine().list_metrics()


def tool_evidence(messages):
    """Report actual presentation errors as errors, not successful tool calls."""
    calls = {
        call["id"]: call["args"]
        for message in messages
        for call in getattr(message, "tool_calls", [])
    }
    evidence = []
    for message in messages:
        if message.type != "tool":
            continue
        status = message.status
        try:
            payload = get_payload(message)
        except (ValueError, TypeError, KeyError):
            status = "error"
            payload = message.content
        evidence.append({
            "tool": message.name, "status": status,
            "arguments": calls.get(message.tool_call_id, {}),
            "result": payload,
        })
    return evidence


def audit_queries(evidence):
    """Reconstruct the exact governed query plans from successful metric records.

    This is developer-only and does not send SQL back through the model.
    """
    if evidence["status"] != "success":
        return []
    if evidence["tool"] in {"group_metric", "show_grouped_metric"}:
        payload = evidence["result"]
        sql, params = SemanticEngine().compile_grouped_metric(
            payload["metric_id"], payload["group_by"], payload["filters"],
            payload["segment"], payload["order"], payload["limit"],
        )
        return [{"sql": sql.strip(), "parameters": params}]
    if evidence["tool"] not in {"calculate_metric", "calculate_metrics", "show_kpis"}:
        return []
    payload = evidence["result"]
    records = [payload] if evidence["tool"] == "calculate_metric" else payload["metrics"]
    groups = {}
    for record in records:
        # Filters/segment are JSON-compatible verified result metadata.
        key = json.dumps([record["filters"], record["segment"]], sort_keys=True)
        groups.setdefault(key, []).append(record["metric_id"])
    engine = SemanticEngine()
    queries = []
    for key, names in groups.items():
        filters, segment = json.loads(key)
        queries.extend(engine.compile_metrics(names, filters, segment))
    return queries


def format_metric(value, unit):
    """Format governed metric values."""
    if value is None:
        return "Unavailable"
    if unit == "USD":
        return f"${float(value):,.2f}"
    if unit == "count":
        return f"{int(value):,}"
    if unit in ("%", "percent", "percentage"):
        return f"{float(value):,.2f}%"
    return f"{float(value):,.2f} {unit}"


def format_scope(filters, segment=None):
    """Build scope labels from verified metric metadata."""
    return " · ".join(
        f"{key.replace('_', ' ').capitalize()}: {value}"
        for scope in (filters or {}, segment or {})
        for key, value in scope.items()
    ) or "Full observed dataset"


def render_kpis(cards):
    """Display governed KPIs and optional baseline comparisons."""
    first = cards[0]
    scope = format_scope(first.get("filters"), first.get("segment"))
    if "baseline_filters" in first:
        scope += " | Baseline: " + format_scope(
            first["baseline_filters"], first.get("segment")
        )
    st.caption(scope)
    columns = st.columns(min(len(cards), 4))

    for index, card in enumerate(cards):
        unit = card["unit"]
        change = card.get("change_pct")
        with columns[index % len(columns)]:
            st.metric(
                label=card["label"],
                value=format_metric(card["value"], unit),
                delta=f"{change:+.2f}%" if change is not None else None,
                delta_color="off",
                border=True,
            )
            if "baseline_value" in card:
                st.caption(f"Baseline: {format_metric(card['baseline_value'], unit)}")


def render_response(report, developer_mode=False):
    """Display analytical findings and optional execution details."""

    for presentation in report.get("presentations", []):
        output = presentation["output"]

        if presentation["kind"] == "kpi":
            st.markdown(f"**{presentation['title']}**")
            render_kpis(output)

        elif isinstance(output, pd.DataFrame):
            st.markdown(f"**{presentation['title']}**")
            scope = presentation.get("scope", {})
            config = {}
            if scope:
                metric = scope["metric_id"]
                label = metric.replace("_", " ").capitalize()
                unit = scope["unit"]
                config[metric] = st.column_config.NumberColumn(
                    f"{label} ({unit})",
                    format="$%.2f" if unit == "USD" else (
                        "%d" if unit == "count" else "%.2f"
                    ),
                )
            st.dataframe(output, hide_index=True, width="stretch", column_config=config)

        else:
            st.plotly_chart(
                output,
                width="stretch",
                key=presentation["key"],
            )
        for note in presentation.get("notes", []):
            st.caption(note)
        summary = presentation.get("summary", "")
        if summary and summary not in report.get("answer", ""):
            st.markdown(summary)

    if report.get("answer", "").strip():
        st.markdown(report["answer"])

    for error in report.get("presentation_errors", []):
        st.warning(error)

    if developer_mode:
        usage = report.get("usage", {})
        total = usage.get("total_tokens", report.get("tokens", 0))

        cache_info = (
            f" | {usage['cache_hit_rate']:.1f}% input cached"
            if usage else ""
        )

        st.caption(
            f"{report['provider'].upper()} | "
            f"{report.get('model_calls', 0)} model calls | "
            f"{len(report['evidence'])} tool calls | "
            f"{total:,} tokens{cache_info} | "
            f"{report['latency']:.2f}s"
        )

        with st.expander("Execution details"):
            if usage:
                st.json(usage)
            if report.get("investigation_plan"):
                st.markdown("**Investigation plan**")
                st.json(report["investigation_plan"])
            if report.get("requirement_coverage"):
                st.markdown("**Requirement coverage**")
                st.json(report["requirement_coverage"])

            for evidence in report["evidence"]:
                st.markdown(f"**{evidence['tool']}**")
                st.caption(f"Status: {evidence['status']}")
                st.json(evidence.get("arguments", {}))
                st.write(evidence["result"])
                for plan in audit_queries(evidence):
                    st.code(plan["sql"], language="sql")
                    st.caption(f"Parameters: {plan['parameters']}")


def transcript_text(report):
    """Export response text and verified KPI values."""
    parts = []
    for presentation in report.get("presentations", []):
        parts.append(presentation["title"])
        if presentation["kind"] == "kpi":
            for card in presentation["output"]:
                line = f"{card['label']}: {format_metric(card['value'], card['unit'])}"
                if "baseline_value" in card:
                    line += f" | Baseline: {format_metric(card['baseline_value'], card['unit'])}"
                    if card.get("change_pct") is not None:
                        line += f" | Change: {card['change_pct']:+.2f}%"
                parts.append(line)
        elif isinstance(presentation["output"], pd.DataFrame):
            parts.append(presentation["output"].to_string(index=False))
        else:
            parts.append("[See chart in RUDA.]")
        parts.extend(presentation.get("notes", []))
        summary = presentation.get("summary", "")
        if summary and summary not in report.get("answer", ""):
            parts.append(summary)
    parts.append(report.get("answer", ""))
    return "\n\n".join(part for part in parts if part)


def render_analyst():
    """Provide conversational access to retail intelligence."""

    st.title("RUDA the Analyst")
    st.caption(
        "Explore retail performance, investigate findings "
        "and ask follow-up questions."
    )

    st.session_state.setdefault("chat_history", [])
    st.session_state.setdefault("agent_history", [])

    chat = st.session_state["chat_history"]
    pending = st.session_state.get("pending_investigation")

    with st.sidebar:
        st.title("RUDA the Analyst")

        if st.button("New conversation", width="stretch", disabled=pending is not None):
            st.session_state["chat_history"] = []
            st.session_state["agent_history"] = []
            st.rerun()

        with st.expander("Data catalogue"):
            st.caption("Governed metrics · Historical study periods · USD")

            st.dataframe(
                load_catalogue(),
                column_order=["label", "description", "unit"],
                hide_index=True,
                width="stretch",
            )

        with st.expander("Settings"):
            provider = st.selectbox(
                "Model provider",
                ["openai", "gemini"],
                format_func=lambda name: {
                    "openai": "OpenAI",
                    "gemini": "Google Gemini",
                }[name],
                disabled=bool(chat) or pending is not None,
                key="analyst_provider",
            )

            developer_mode = st.toggle(
                "Developer mode", value=False
            )

        if chat:
            transcript = "\n\n".join(
                f"## Question\n\n{turn['question']}\n\n"
                f"## Analysis\n\n{transcript_text(turn)}"
                for turn in chat
            )

            st.download_button(
                "Download conversation",
                data=transcript,
                file_name="retail_conversation.md",
                mime="text/markdown",
                key="download_conversation",
            )

    suggested_question = None
    preset_overview = False

    if not chat and pending is None:
        st.subheader("What would you like to explore?")

        suggestions = [
            (
                "Retail performance",
                "Summarise historical retail performance using "
                "KPI cards for retailer revenue, active households, "
                "total baskets and average basket revenue.",
            ),
            (
                "Revenue investigation",
                "Investigate the revenue increase in week 92 "
                "and visualise the main revenue drivers.",
            ),
            (
                "Customer intelligence",
                "Show revenue concentration by customer segment.",
            ),
            (
                "Product performance",
                "Compare department revenue contributions "
                "between weeks 91 and 92 using a chart.",
            ),
        ]

        columns = st.columns(2)

        for index, (label, prompt) in enumerate(suggestions):
            if columns[index % 2].button(
                label,
                help=prompt,
                key=f"suggestion_{index}",
                width="stretch",
            ):
                suggested_question = prompt
                preset_overview = index == 0

    # Display the complete conversation.
    for turn in chat:
        with st.chat_message("user"):
            st.markdown(turn["question"])

        with st.chat_message("assistant"):
            render_response(turn, developer_mode)

    question = st.chat_input(
        "Ask RUDA about your retail data", disabled=pending is not None
    ) or suggested_question

    if pending is None:
        if not question or not question.strip():
            return
        question = question.strip()
        pending = {
            "question": question,
            "provider": provider,
            "start": perf_counter(),
            "future": asyncio.run_coroutine_threadsafe(
                investigate(question, provider, history=st.session_state["agent_history"],
                            preset_overview=preset_overview),
                get_event_loop(),
            ),
        }
        # Retain the running future across reruns. A rerun must not submit
        # the same investigation a second time and consume more API credits.
        st.session_state["pending_investigation"] = pending

    with st.chat_message("user"):
        st.markdown(pending["question"])

    with st.chat_message("assistant"), st.spinner("Investigating..."):
        try:
            remaining = max(0, INVESTIGATION_TIMEOUT - (perf_counter() - pending["start"]))
            result = pending["future"].result(timeout=remaining)
            messages = result["messages"]
            turn_messages = current_turn(messages)
            response = get_response(result)
            presentations, presentation_errors = collect_presentations(
                turn_messages, messages
            )

            if not (response.answer.strip() or presentations):
                raise RuntimeError("Investigation returned no usable output")
            for index, presentation in enumerate(presentations):
                presentation["key"] = f"chart_{len(chat)}_{index}"

            report = {
                "presentations": presentations,
                "presentation_errors": presentation_errors,
                "question": pending["question"],
                "provider": pending["provider"],
                **response.model_dump(),
                "evidence": tool_evidence(turn_messages),
                "usage": summarise_usage([*turn_messages, *result.get("planning_messages", [])]),
                "investigation_plan": result.get("investigation_plan"),
                "requirement_coverage": result.get("requirement_coverage", []),
                "model_calls": result.get("model_calls", sum(m.type == "ai" for m in turn_messages)),
                "latency": perf_counter() - pending["start"],
            }
            st.session_state["agent_history"] = prepare_history(messages)
            chat.append(report)
            st.session_state.pop("pending_investigation", None)

        except TimeoutError:
            pending["future"].cancel()
            st.session_state.pop("pending_investigation", None)
            st.error("The investigation timed out. Try a narrower question.")
            return
        except Exception:
            st.session_state.pop("pending_investigation", None)
            logging.exception("Investigation failed")
            st.error("The investigation could not be completed. Please try again.")
            return

    st.rerun()


render_analyst()
