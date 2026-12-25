"""Evaluate agent accuracy, groundedness and performance."""

import argparse
import asyncio
import json
import math
import os
import re
from datetime import datetime, timezone
from pathlib import Path
from time import perf_counter

from src.llm import summarise_usage
from src.scopes import normalise_segment, same_scope


CASES = Path(__file__).with_name("agent_cases.json")


def load_cases():
    """Load the evaluation dataset."""
    return json.loads(CASES.read_text(encoding="utf-8"))


def expand_metric_calls(calls):
    """Accept a governed batch as evidence for its individual metric requests."""
    expanded = list(calls)
    for call in calls:
        # The direct grouped presentation executes the same governed query.
        if call["name"] == "show_grouped_metric":
            expanded.append({**call, "name": "group_metric"})
        if call["name"] not in {"calculate_metrics", "show_kpis"}:
            continue
        args = call["args"]
        names = args.get("names")
        if names is None and call["name"] == "show_kpis":
            names = ["retailer_revenue", "active_households", "total_baskets", "average_basket_revenue"]
        scopes = [args.get("filters") or {}]
        if args.get("baseline_filters") is not None:
            scopes.append(args["baseline_filters"])
        for filters in scopes:
            for name in names or []:
                expanded.append({
                    "name": "calculate_metric",
                    "args": {"name": name, "filters": filters, "segment": args.get("segment") or {}},
                    "id": call["id"],
                })
    return expanded


def validate_arguments(case, calls):
    """Identify missing expected tool calls and arguments."""
    def matches(expected, actual):
        if expected["name"] != actual["name"]:
            return False
        for key, value in expected["args"].items():
            other = actual["args"].get(key)
            if key == "segment":
                if not same_scope(normalise_segment(other), normalise_segment(value)):
                    return False
            elif key in {"filters", "baseline_filters"}:
                if not same_scope(other, value):
                    return False
            elif key == "threshold" and other is None and value == 3.5:
                continue  # MCP's registered default.
            elif other != value:
                return False
        return True

    return [
        expected for expected in case.get("expected_tool_calls", [])
        if not any(matches(expected, call) for call in expand_metric_calls(calls))
    ]


def displayed_answer(result, messages, turn):
    """Evaluate what the user can see: response text and rendered data."""
    from src.agent import get_response
    from src.visualisation import collect_presentations

    parts = [get_response(result).answer]
    presentations, presentation_errors = collect_presentations(turn, messages)
    for presentation in presentations:
        parts.append(presentation["title"])
        output = presentation["output"]
        if presentation["kind"] == "kpi":
            for card in output:
                parts.append(f"{card['label']}: {card['value']} {card['unit']} "
                             f"filters={card['filters']} segment={card['segment']}")
                if "baseline_value" in card:
                    parts.append(f"Baseline {card['baseline_filters']}: "
                                 f"{card['baseline_value']}; change {card['change_pct']}%")
        elif presentation["kind"] == "table":
            parts.append(output.to_string(index=False))
        else:
            for trace in output.data:
                parts.append(f"{trace.name or presentation['title']}: "
                             + "; ".join(f"{x}: {y}" for x, y in zip(trace.x, trace.y)))
        parts.extend(presentation.get("notes", []))
        if presentation.get("summary"):
            parts.append(presentation["summary"])
    return "\n".join(parts), presentation_errors, presentations


def validate_presentations(case, presentations):
    """Check actual rendered scopes and row coverage, not just mentioned numbers."""
    actual = []
    for item in presentations:
        record = {"kind": item["kind"], **item.get("scope", {}),
                  "row_count": item.get("row_count")}
        if item["kind"] == "table":
            record["row_count"] = len(item["output"])
        elif item["kind"] == "line":
            record["series"] = sorted(trace.name for trace in item["output"].data)
            record["row_count"] = sum(len(trace.y) for trace in item["output"].data)
        actual.append(record)

    def matches(expected, record):
        for key, value in expected.items():
            other = record.get(key)
            if key in {"filters", "segment"}:
                if not same_scope(value, other):
                    return False
            elif key == "series":
                if sorted(value) != other:
                    return False
            elif value != other:
                return False
        return True

    return [expected for expected in case.get("expected_presentations", [])
            if not any(matches(expected, record) for record in actual)]


def missing_expected_values(case, answer):
    """Check exact values, allowing display rounding only for designated cases."""
    if not case.get("allow_rounded_values"):
        numbers = [(float(value.replace(",", "")), 0.01)
                   for value in re.findall(r"-?\d[\d,]*(?:\.\d+)?", answer)]
    else:
        numbers = []
        for raw, suffix in re.findall(r"(-?\d[\d,]*(?:\.\d+)?)([kKmMbB](?![A-Za-z]))?", answer):
            value = raw.replace(",", "")
            scale = {"": 1, "k": 1000, "m": 1000000, "b": 1000000000}[suffix.lower()]
            decimals = len(value.partition(".")[2])
            # E.g. $113.2k represents $113,200 rounded to the nearest $100.
            tolerance = max(0.01, scale * 10**(-decimals) / 2)
            numbers.append((float(value) * scale, tolerance))
    return [value for value in case["expected_values"]
            if not any(math.isclose(value, number, rel_tol=0, abs_tol=tolerance)
                       for number, tolerance in numbers)]


def evaluate_response(case, result):
    """Evaluate current-turn evidence, displayed values, and performance."""
    from src.agent import current_turn
    from src.visualisation import get_payload

    messages = result["messages"]
    turn = current_turn(messages)
    answer, presentation_errors, presentations = displayed_answer(result, messages, turn)
    missing = missing_expected_values(case, answer)
    calls = [call for message in turn for call in getattr(message, "tool_calls", [])]
    evidence = []
    compression = []
    for message in turn:
        if message.type != "tool":
            continue
        status = message.status
        try:
            data = get_payload(message)
        except (ValueError, TypeError, KeyError):
            status, data = "error", message.content
        evidence.append({
            "tool": message.name, "call_id": message.tool_call_id,
            "status": status, "content": data,
        })
        context = (message.artifact or {}).get("ruda_context")
        if context:
            compression.append({"tool": message.name, **context})

    successful_ids = {item["call_id"] for item in evidence if item["status"] == "success"}
    successful_calls = [call for call in calls if call["id"] in successful_ids]
    tool_names = {call["name"] for call in expand_metric_calls(successful_calls)}
    errors = [item["tool"] for item in evidence if item["status"] == "error"]
    return {
        "numerical_pass": not missing if case["expected_values"] else None,
        "missing_values": missing,
        "missing_tools": sorted(set(case["required_tools"]) - tool_names),
        "missing_tool_arguments": validate_arguments(case, successful_calls),
        "tool_calls": len(calls),
        "tool_trace": calls,
        "successful_tool_trace": successful_calls,
        "tool_evidence": evidence,
        "tool_context": compression,
        "tool_errors": errors,
        "presentation_errors": presentation_errors,
        "missing_presentations": validate_presentations(case, presentations),
        "model_calls": result.get("model_calls", sum(m.type == "ai" for m in turn)),
        **summarise_usage([*turn, *result.get("planning_messages", [])]),
        "investigation_plan": result.get("investigation_plan"),
        "response_validation_errors": (
            (result.get("investigation_plan") or {}).get("response_review", {}).get("issues", [])
        ),
        "planning_usage_reported": (
            bool(result.get("planning_messages")) and all(
                getattr(message, "usage_metadata", None)
                for message in result["planning_messages"]
            ) if result.get("investigation_plan") else None
        ),
        "requirement_coverage": result.get("requirement_coverage", []),
        "uncovered_requirements": [
            item for item in result.get("requirement_coverage", [])
            if item["status"] != "verified"
        ],
        "semantic_review": case.get("expected_behaviour"),
        "answer": answer,
    }


def evaluate_saved(path):
    """Validate recorded tool arguments without API calls."""

    cases = {case["id"]: case for case in load_cases()}
    report = json.loads(Path(path).read_text(encoding="utf-8"))

    for result in report["results"]:
        case = cases[result["case_id"]]

        if not case.get("expected_tool_calls"):
            continue

        calls = result.get("successful_tool_trace")

        # Support older evaluation reports.
        if calls is None:
            if "tool_trace" not in result or result.get("tool_errors"):
                print(f"{case['id']}: REVIEW REQUIRED")
                continue

            calls = result["tool_trace"]

        missing = validate_arguments(case, calls)

        print(f"{case['id']}: {'FAIL' if missing else 'PASS'}")

        if missing:
            print(json.dumps(missing, indent=2))


async def evaluate_semantics(path, provider, case_id=None):
    """Assess saved answers using an LLM judge."""

    from tests.semantic_judge import judge_response

    cases = {case["id"]: case for case in load_cases()}
    path = Path(path)
    report = json.loads(path.read_text(encoding="utf-8"))

    selected = [
        result for result in report["results"]
        if not case_id or result["case_id"] == case_id
    ]

    if not selected:
        raise ValueError(f"No matching evaluation cases: {case_id}")

    for result in selected:
        start = perf_counter()

        try:
            assessment = await judge_response(
                cases[result["case_id"]], result, provider
            )
        except Exception as error:
            assessment = {"error": str(error)}

        assessment["judge_provider"] = provider
        assessment["latency_seconds"] = round(
            perf_counter() - start, 2
        )

        result["semantic_assessment"] = assessment

        print(f"\n{result['case_id']}")
        print(json.dumps(assessment, indent=2))

    timestamp = datetime.now(timezone.utc)

    output = path.with_name(
        f"{path.stem}_judged_{provider}_{timestamp:%Y%m%d_%H%M%S_%f}.json"
    )

    output.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8",
    )

    print(f"\nSemantic evaluation saved: {output}")


def describe_failure(error):
    """Preserve the underlying provider/transport error, not just its wrapper."""
    def safe_message(exc):
        message = str(exc)
        for key in ("OPENAI_API_KEY", "GOOGLE_API_KEY", "GEMINI_API_KEY"):
            secret = os.getenv(key)
            if secret:
                message = message.replace(secret, "[REDACTED]")
        return re.sub(r"(?i)([?&](?:key|api_key)=)[^&\s]+", r"\1[REDACTED]", message)

    seen = set()

    def leaves(exc):
        if id(exc) in seen:
            return
        seen.add(id(exc))
        if isinstance(exc, BaseExceptionGroup):
            for child in exc.exceptions:
                yield from leaves(child)
        else:
            yield {"type": type(exc).__name__, "message": safe_message(exc)}
            cause = exc.__cause__ or (None if exc.__suppress_context__ else exc.__context__)
            if cause is not None and cause is not exc:
                yield from leaves(cause)

    return {"error": safe_message(error), "error_details": list(leaves(error))}


async def evaluate(provider, case_id=None, suite=None):
    """Run live evaluation cases and persist results."""

    from src.agent import investigate

    cases = load_cases()

    if case_id:
        cases = [case for case in cases if case["id"] == case_id]
    if suite:
        cases = [case for case in cases if case.get("suite") == suite]

    if not cases:
        raise ValueError(f"No evaluation cases found: {case_id or suite}")

    results = []

    for case in cases:
        start = perf_counter()
        print(f"\n{case['id']} | {case['category']}")

        try:
            result = await investigate(case["question"], provider)
            report = evaluate_response(case, result)

        except Exception as error:
            report = describe_failure(error)

        report.update({
            "case_id": case["id"],
            "category": case["category"],
            "latency_seconds": round(perf_counter() - start, 2),
        })

        results.append(report)

        # Preserve full evidence without cluttering the terminal.
        summary = {
            key: value for key, value in report.items()
            if key != "tool_evidence"
        }

        print(json.dumps(summary, indent=2))

    timestamp = datetime.now(timezone.utc)
    output = CASES.parent / "results"
    output.mkdir(exist_ok=True)

    path = output / f"{provider}_{timestamp:%Y%m%d_%H%M%S_%f}.json"

    path.write_text(
        json.dumps({
            "provider": provider,
            "timestamp": timestamp.isoformat(),
            "results": results,
        }, indent=2),
        encoding="utf-8",
    )

    print(f"\nEvaluation results saved: {path}")

def summarise_report(report):
    """Summarise recorded quality and usage without calling any model."""
    results = report["results"]
    if not results:
        raise ValueError("Cannot compare an empty evaluation report.")
    failures = ("missing_values", "missing_tools", "missing_tool_arguments",
                "tool_errors", "presentation_errors", "missing_presentations", "uncovered_requirements",
                "response_validation_errors")
    passed = [r["case_id"] for r in results if not r.get("error")
              and r.get("numerical_pass") is not False
              and not any(r.get(key) for key in failures)]
    reviewed = [r["semantic_assessment"] for r in results
                if "total_score" in r.get("semantic_assessment", {})]
    usage = [r for r in results if "uncached_input_tokens" in r]
    return {
        "provider": report["provider"], "cases": len(results),
        "completed_cases": sum(not r.get("error") for r in results),
        "model_calls": sum(r.get("model_calls", 0) for r in usage),
        "total_tokens": sum(r.get("total_tokens", 0) for r in usage),
        "deterministic_passes": len(passed), "failed_cases": [
            r["case_id"] for r in results if r["case_id"] not in passed
        ],
        "semantic_reviewed": len(reviewed),
        "mean_semantic_score_out_of_10": (
            round(sum(a["total_score"] for a in reviewed) / len(reviewed), 2)
            if reviewed else None
        ),
        "critical_semantic_failures": (
            sum(a["critical_failure"] for a in reviewed) if reviewed else None
        ),
        "judge_providers": sorted({a["judge_provider"] for a in reviewed
                                   if a.get("judge_provider")}),
        "usage_reported_cases": len(usage),
        "uncached_input_tokens": sum(r["uncached_input_tokens"] for r in usage),
        "cached_input_tokens": sum(r.get("cached_input_tokens", 0) for r in usage),
        "output_tokens": sum(r.get("output_tokens", 0) for r in usage),
        "mean_latency_seconds": round(
            sum(r["latency_seconds"] for r in results) / len(results), 2
        ),
    }


def compare_reports(first_path, second_path):
    """Compare the same cases from two saved provider runs."""
    reports = [json.loads(Path(path).read_text(encoding="utf-8"))
               for path in (first_path, second_path)]
    if {r["case_id"] for r in reports[0]["results"]} != {
        r["case_id"] for r in reports[1]["results"]
    }:
        raise ValueError("Compare reports from the same evaluation cases.")
    comparison = [summarise_report(report) for report in reports]
    print(json.dumps(comparison, indent=2))
    if any(row["usage_reported_cases"] != row["cases"] for row in comparison):
        print("Usage comparison incomplete: failed cases may have unreported API usage.")
    if (any(row["semantic_reviewed"] != row["cases"] for row in comparison)
            or comparison[0]["judge_providers"] != comparison[1]["judge_providers"]):
        print("Semantic comparison is provisional: use the same judge on both full reports.")
    return comparison


if __name__ == "__main__":
    parser = argparse.ArgumentParser()

    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--provider", choices=["openai", "gemini"])
    mode.add_argument("--offline")
    mode.add_argument("--judge")
    mode.add_argument("--compare", nargs=2, metavar=("REPORT_A", "REPORT_B"))

    parser.add_argument("--judge-provider", choices=["openai", "gemini"])
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--case")
    selection.add_argument("--suite", choices=["commercial"])
    args = parser.parse_args()

    if args.suite and not args.provider:
        parser.error("--suite requires --provider")

    if args.compare:
        compare_reports(*args.compare)

    elif args.judge:
        if not args.judge_provider:
            parser.error("--judge requires --judge-provider")

        asyncio.run(
            evaluate_semantics(args.judge, args.judge_provider, args.case)
        )

    elif args.offline:
        evaluate_saved(args.offline)

    else:
        asyncio.run(evaluate(args.provider, args.case, args.suite))