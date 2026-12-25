"""Validate planned response structure and render governed report facts.

Validation is deliberately deterministic: it checks declared requirement
coverage, evidence references and report contracts, not semantic truth of
arbitrary prose. It never calls a model or consults evaluation fixtures.
"""

from decimal import Decimal, InvalidOperation
from typing import Literal

from pydantic import BaseModel, Field


class EvidenceReference(BaseModel):
    source: str = Field(description="Exact evidence ID from the supplied results, e.g. E1.")
    segments: list[str] = Field(
        description="Optional segment labels or @highest_revenue for segmentation; [] uses the full segment profile. Other tools use []."
    )


class RequirementFinding(BaseModel):
    requirement: str = Field(description="One exact declared requirement label.")
    status: Literal["answered", "partial", "unsupported"]
    text: str = Field(
        description="Concise commercial finding or explanation of missing evidence."
    )
    evidence: list[EvidenceReference]


class InvestigationResponse(BaseModel):
    findings: list[RequirementFinding] = Field(
        description="Exactly one finding per declared requirement, in request order."
    )


def _number(value):
    result = Decimal(str(value))
    if not result.is_finite():
        raise ValueError("Non-finite analytical value.")
    return result


def _segment_facts(payload, selection):
    """Resolve selected RFM rows and format their required value measures.

    Each selected segment's revenue, revenue share, household count and
    household share are rendered as a single governed reporting unit.
    """
    if not isinstance(payload, dict) or not isinstance(payload.get("segments"), list):
        raise ValueError("Segmentation evidence has no segment records.")
    rows = payload["segments"]
    if not rows:
        raise ValueError("Segmentation evidence is empty.")
    by_name = {row["segment"]: row for row in rows}
    normalised = {}
    for name in by_name:
        normalised.setdefault(name.strip().casefold(), []).append(name)
    ranked = sorted(rows, key=lambda row: _number(row["total_revenue"]), reverse=True)
    names = []
    unresolved = []
    for selected in selection:
        key = selected.strip().casefold()
        if key == "@highest_revenue":
            maximum = _number(ranked[0]["total_revenue"])
            matches = [row["segment"] for row in ranked if _number(row["total_revenue"]) == maximum]
        else:
            matches = [selected] if selected in by_name else normalised.get(key, [])
            if len(matches) != 1:
                unresolved.append(selected)
                continue
        for name in matches:
            if name not in names:
                names.append(name)

    # Selector is a display preference, not evidence. Fall back to the
    # actual segment rows, never guess a matching name.
    fallback = not names or bool(unresolved)
    if fallback:
        names = [row["segment"] for row in ranked]
    facts = []
    for name in names:
        row = by_name[name]
        revenue = _number(row["total_revenue"])
        share = _number(row["revenue_pct"])
        households = _number(row["households"])
        population_share = _number(row["household_pct"])
        # Use the actual RFM measurements as well as the segment totals.
        # Null recency/basket values (e.g. no observed purchases) stay unavailable.
        behaviour = []
        for key, label, monetary in (
            ("median_revenue", "median household retailer revenue", True),
            ("median_frequency", "median distinct baskets per household", False),
            ("median_recency", "median days since last recorded purchase", False),
            ("median_basket_revenue", "median household-level average basket revenue", True),
        ):
            if row.get(key) is not None:
                value = _number(row[key])
                prefix = "$" if monetary else ""
                displayed = format(value, ",.2f")
                if not prefix:
                    displayed = displayed.rstrip("0").rstrip(".")
                behaviour.append(f"{label}: {prefix}{displayed}")
        fact = (
            f"**{name}:** ${revenue:,.2f} retailer revenue "
            f"({share:.2f}% of eligible-household revenue); "
            f"{households:,.0f} households ({population_share:.2f}% of eligible households)."
        )
        if behaviour:
            fact += " " + "; ".join(behaviour) + "."
        facts.append((name, fact))

    start, end = int(payload["start_week"]), int(payload["end_week"])
    eligible = int(payload["eligible_households"])
    # This is the governed eligibility definition (BR027), parameterised by
    # the actual tool result rather than paraphrased by a model.
    scope = (
        f"Segmentation scope: study weeks {start}–{end}; "
        f"{eligible:,} eligible households. Households first observed at or "
        f"after week {start} are excluded. Recency is relative to the final day of week {end}. "
        "Historical purchasing behaviour "
        "does not establish future customer value, churn or campaign responsiveness."
    )
    return facts, scope, {
        "selection_mode": "full_profile" if fallback else "selected_segments",
        "selected_segments": names,
        "unresolved_selectors": unresolved,
    }


def _cell(value):
    return str(value).replace("|", "\\|").replace("\n", " ").replace("\r", " ")


def _money(value, signed=False):
    number = _number(value)
    sign = "-" if number < 0 else "+" if signed and number > 0 else ""
    return f"{sign}${abs(number):,.2f}"


def _percent(value, signed=False):
    if value is None:
        return "Unavailable"
    return f"{_number(value):+.2f}%" if signed else f"{_number(value):.2f}%"


def _department_report(payload):
    """Render every returned department row; never silently truncate a comparison."""
    rows = payload.get("departments")
    if not isinstance(rows, list) or not rows:
        return None
    start, end = int(payload["baseline_week"]), int(payload["target_week"])
    lines = [
        f"**Department revenue movements: week {start} to week {end} (USD)**",
        "",
        f"| Department | Week {start} | Week {end} | Change | Growth | Share of total change |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for row in rows:
        lines.append(
            f"| {_cell(row['department'])} | ${_number(row['baseline_revenue']):,.2f} | "
            f"${_number(row['target_revenue']):,.2f} | "
            f"{_money(row['revenue_change'], signed=True)} | "
            f"{_percent(row.get('growth_pct'), signed=True)} | "
            f"{_percent(row.get('contribution_pct'))} |"
        )
    if payload.get("total_departments", len(rows)) > len(rows):
        lines += ["", f"Showing {len(rows)} of {payload['total_departments']} departments. "
                   f"Net contribution of the omitted departments: "
                   f"{_money(payload['omitted_revenue_change'], signed=True)}."]
    lines += ["", "Department contributions describe the same revenue movement as "
              "purchasing-driver decomposition and must not be added to it."]
    return "\n".join(lines)


def _lmdi_report(payload):
    """Render the actual additive decomposition rather than model-transcribed values."""
    contributions = payload.get("contributions")
    if not isinstance(contributions, dict) or not contributions:
        return None
    start, end = int(payload["baseline_week"]), int(payload["target_week"])
    shares = payload.get("contribution_pct") or {}
    lines = [
        f"**Purchasing drivers: week {start} to week {end} (USD)**",
        "",
        "| Driver | Revenue contribution | Share of change |",
        "|---|---:|---:|",
    ]
    for key, value in contributions.items():
        lines.append(f"| {_cell(key.replace('_', ' ').capitalize())} | "
                     f"{_money(value, signed=True)} | {_percent(shares.get(key))} |")
    lines += [
        f"| **Total revenue change** | **{_money(payload['revenue_change'], signed=True)}** | |",
        "",
        "These are additive mathematical contributions, not causal effects.",
    ]
    return "\n".join(lines)


REPORT_BUILDERS = {
    "analyse_department_contributions": _department_report,
    "decompose_revenue_change": _lmdi_report,
}


def validate_response(requirements, response, evidence, *, unmapped_requirements=None):
    """Validate one finding per requirement and render factual report blocks.

    Evidence uses short IDs mapped to real call IDs, planned requirement
    labels, retrieval status and complete tool payloads. References are
    checked against the current execution, never the model's assertions.
    Supplemental references are recorded; semantic relevance is not inferred.
    A reported unsupported requirement is valid when clearly communicated;
    it is not evidence that an unsupported analysis succeeded.
    """
    requirements = list(dict.fromkeys(label.strip() for label in requirements))
    allowed = set(requirements)
    unmapped = set(unmapped_requirements or [])
    findings = {}
    issues = []
    if response is None:
        issues.append("Structured synthesis could not be parsed.")
    else:
        for finding in response.findings:
            if finding.requirement not in allowed:
                issues.append(f"Undeclared requirement: {finding.requirement}")
                continue
            findings.setdefault(finding.requirement, []).append(finding)

    sections = []
    checks = []
    rendered_segments = set()
    rendered_scopes = set()
    supporting_reports = {}
    for source_id, source in evidence.items():
        builder = REPORT_BUILDERS.get(source["tool"])
        if (
            not builder or source["evidence_status"] != "verified"
            or not allowed.intersection(source["requirements"])
            or source["call_id"] in supporting_reports
        ):
            continue
        try:
            report = builder(source["payload"])
            if report:
                supporting_reports[source["call_id"]] = report
        except (KeyError, ValueError, TypeError, InvalidOperation) as error:
            issues.append(f"Invalid report payload for {source_id}: {error}")

    for requirement in requirements:
        candidates = findings.get(requirement, [])
        problems = []
        linked = []
        blocks = []
        notices = []
        unscheduled = requirement in unmapped
        if unscheduled:
            notices.append("No dedicated query was scheduled for this requirement.")
        if len(candidates) != 1:
            problems.append("Missing finding." if not candidates else "Duplicate findings.")
            finding = None
        else:
            finding = candidates[0]
            if not finding.text.strip():
                problems.append("Empty finding.")
            # Several references to the same result can select different
            # rows. Resolve once, union those selectors and retain [] as an
            # explicit full-profile request. Repetition is a display concern,
            # not a failure of the analytical evidence.
            selections_by_source = {}
            for ref in finding.evidence:
                selections_by_source.setdefault(ref.source, []).append(ref.segments)
            for source_id, selections in selections_by_source.items():
                source = evidence.get(source_id)
                if source is None:
                    problems.append(f"Unknown evidence reference: {source_id}")
                    continue
                selection = list(dict.fromkeys(
                    label for group in selections for label in group
                ))
                if source["tool"] == "analyse_customer_segments" and any(
                    not group for group in selections
                ):
                    selection = []
                if len(selections) > 1:
                    notices.append(f"{source_id}: merged {len(selections)} references to one result.")
                # A plan schedules retrieval, not exclusive evidence ownership.
                # Additional current-turn evidence can support a finding.
                planned_link = requirement in source["requirements"]
                status = source["evidence_status"]
                usable = status in {"verified", "partial"}
                linked.append({
                    "source": source_id, "call_id": source["call_id"],
                    "evidence_status": status, "planned_link": planned_link,
                })
                if finding.status == "answered" and status != "verified":
                    problems.append(f"Evidence is not fully available: {source_id}")
                if source["tool"] != "analyse_customer_segments":
                    if selection:
                        problems.append(f"Segment selection is invalid for {source_id}.")
                    continue
                if not usable:
                    if selection:
                        problems.append(f"Segment evidence is unavailable: {source_id}")
                    continue
                if finding.status == "unsupported" and not selection:
                    continue
                try:
                    facts, scope, selection_review = _segment_facts(source["payload"], selection)
                    blocks.append((source["call_id"], facts, scope))
                    linked[-1]["segment_selection"] = selection_review
                    if selection_review["selection_mode"] == "full_profile":
                        notices.append(f"{source_id}: complete verified segment profile rendered.")
                except (KeyError, ValueError, TypeError, InvalidOperation) as error:
                    problems.append(
                        f"Invalid segmentation payload for {source_id}: {type(error).__name__}: {error}"
                    )

            if unscheduled:
                if finding.status == "answered":
                    problems.append("No query was scheduled; a complete analytical finding cannot be claimed.")
                elif finding.status == "partial" and not any(
                    item["evidence_status"] in {"verified", "partial"} for item in linked
                ):
                    problems.append("Partial finding requires usable current evidence.")
            elif finding.status in {"answered", "partial"} and not any(
                item["evidence_status"] in {"verified", "partial"} and item["planned_link"]
                for item in linked
            ):
                problems.append("No usable planned evidence; supplemental references alone are insufficient.")

        if problems:
            issues.extend(f"{requirement}: {problem}" for problem in problems)
            text = "I could not validate a supported finding for this part of the request."
        else:
            parts = []
            for call_id, facts, scope in blocks:
                for segment, fact in facts:
                    key = (call_id, segment)
                    if key not in rendered_segments:
                        parts.append(fact)
                        rendered_segments.add(key)
                if call_id not in rendered_scopes:
                    parts.append(scope)
                    rendered_scopes.add(call_id)
            if finding.status == "unsupported":
                parts.append("**Evidence insufficient.** " + finding.text.strip())
            elif finding.status == "partial":
                parts.append("**Partial finding.** " + finding.text.strip())
            else:
                parts.append(finding.text.strip())
            if unscheduled:
                parts.append("No dedicated evidence was retrieved for this part; the assessment is limited to the available evidence and governed limitations.")
            text = "\n\n".join(parts)

        sections.append(f"**{requirement.rstrip('.')}**\n\n{text}" if len(requirements) > 1 else text)
        checks.append({
            "requirement": requirement,
            "declared_answer_status": finding.status if finding else None,
            "structural_status": "invalid" if problems else "validated",
            "evidence_references": linked,
            "semantic_sufficiency": "not_assessed",
            "planned_mapping": "unscheduled" if unscheduled else "scheduled",
            "issues": problems,
            "notices": notices,
        })

    # A synthesis failure must not hide a valid retrieved segment profile.
    # Keep this separate from any invalid finding and retain its failure in
    # the review. Do not expand profiles already rendered for a valid selection.
    for source_id, source in evidence.items():
        if (
            source["tool"] != "analyse_customer_segments"
            or source["evidence_status"] != "verified"
            or not allowed.intersection(source["requirements"])
            or source["call_id"] in rendered_scopes
        ):
            continue
        try:
            facts, scope, _ = _segment_facts(source["payload"], [])
            sections.append("\n\n".join([
                "**Verified customer segment profile**",
                *[fact for _, fact in facts],
                scope,
            ]))
            rendered_scopes.add(source["call_id"])
            # This is actual evidence, not proof that a finding was answered.
        except (KeyError, ValueError, TypeError, InvalidOperation) as error:
            issues.append(f"Invalid segment profile for {source_id}: {type(error).__name__}: {error}")

    sections.extend(supporting_reports.values())
    return "\n\n".join(sections), {
        "structural_status": "failed" if issues else "passed",
        "requirements": checks,
        "issues": issues,
        "semantic_completeness": "not_assessed",
    }
