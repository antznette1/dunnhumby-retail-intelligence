"""MCP interface for governed retail intelligence tools."""

from decimal import Decimal
from typing import Annotated, Any, Literal

from mcp.server.fastmcp import FastMCP
from pydantic import Field

from src import revenue_diagnostics as diagnostics
from src.customer_segmentation import (
    START_WEEK,
    END_WEEK,
    get_segment_profiles,
)
from src.semantic_engine import SemanticEngine
from src.scopes import same_scope, split_scope


engine = SemanticEngine()
mcp = FastMCP("Dunnhumby Retail Intelligence")

MAX_BATCH_METRICS = 6
MetricBatch = Annotated[list[str], Field(min_length=1, max_length=MAX_BATCH_METRICS)]
CORE_KPIS = ["retailer_revenue", "active_households", "total_baskets", "average_basket_revenue"]


@mcp.tool()
def list_metrics() -> list[dict]:
    """Discover available business metrics and their definitions."""
    return engine.list_metrics()


@mcp.tool()
def get_metric_definition(name: str) -> dict:
    """Retrieve a metric's calculation, grain and limitations."""
    return engine.get_metric_definition(name)


@mcp.tool()
def calculate_metric(
    name: str,
    filters: dict[str, Any] | None = None,
    segment: dict[str, Any] | None = None,
) -> dict:
    """Calculate a governed business metric.

    Filters: study_week, study_day, household_key, store_id, or
    applicable campaign filters. Segment: department, product_id, brand,
    commodity_desc, sub_commodity_desc. Example: filters={"study_week": 92},
    segment={"department": "GROCERY"}. Never put department in filters.
    """
    filters, segment = split_scope(filters, segment)
    result = engine.execute_metric(name, filters, segment)

    return compact_metric(result)


def compact_metric(result):
    """Keep full SQL in the semantic engine and compact model-facing evidence."""
    return {
        key: str(result[key]) if isinstance(result[key], Decimal) else result[key]
        for key in ("metric_id", "label", "value", "unit", "filters", "segment", "limitations")
    }


@mcp.tool()
def calculate_metrics(
    names: MetricBatch,
    filters: dict[str, Any] | None = None,
    segment: dict[str, Any] | None = None,
    baseline_filters: dict[str, Any] | None = None,
) -> dict:
    """Calculate up to six governed metrics in one request.

    Use for KPI summaries and comparisons.
    Filters define the target scope.
    Baseline filters optionally define a comparison scope.
    Both scopes use the same segment. Batch only metrics supporting the same
    filters. Weekly promotion measures must be transaction metrics; coupon
    redemption events use redemption_day, not study_week.
    """

    if not 1 <= len(names) <= MAX_BATCH_METRICS:
        raise ValueError("Select between one and six metrics.")

    names = [engine.resolve_metric(name) for name in names]
    if len(names) != len(set(names)):
        raise ValueError("Metric names must be distinct.")

    filters, segment = split_scope(filters, segment)
    scopes = [filters]

    if baseline_filters is not None:
        baseline_filters, baseline_segment = split_scope(baseline_filters, segment)
        if not same_scope(segment, baseline_segment):
            raise ValueError("Target and baseline must use the same product segment.")
        if same_scope(baseline_filters, scopes[0]):
            raise ValueError("Target and baseline scopes must differ.")

        scopes.append(baseline_filters)

    results = [
        compact_metric(result)
        for scope in scopes
        for result in engine.execute_metrics(names, scope, segment)
    ]

    return {"metrics": results}


@mcp.tool()
def group_metric(
    name: str,
    group_by: list[str],
    filters: dict[str, Any] | None = None,
    segment: dict[str, Any] | None = None,
    order: Literal["dimension", "highest", "lowest"] = "dimension",
    limit: int | None = None,
) -> dict:
    """Calculate a registered transaction metric by one or two dimensions.

    Dimensions: study_week, store_id, department, brand, commodity_desc,
    sub_commodity_desc. For weeks 89–92 use filters study_week [89,90,91,92].
    For top five departments use group_by department, order highest, limit 5.
    Compare several departments over time in one query: group by study_week
    and department and pass the department list in segment.
    Omit limit for all groups (maximum 120); narrow larger requests.
    Rows contain dimension fields and the registered metric ID as a column.
    Only observed groups are returned. Counts and averages are recalculated
    within each group. Contextual ratios are not supported.
    """
    filters, segment = split_scope(filters, segment)
    result = engine.execute_grouped_metric(
        name, group_by, filters, segment, order, limit
    )
    result.pop("sql")
    result.pop("parameters")
    result["rows"] = [
        {key: str(value) if isinstance(value, Decimal) else value
         for key, value in row.items()}
        for row in result["rows"]
    ]
    return result


@mcp.tool()
def show_grouped_metric(
    name: str,
    group_by: list[str],
    kind: Literal["line", "bar", "table"],
    filters: dict[str, Any] | None = None,
    segment: dict[str, Any] | None = None,
    order: Literal["dimension", "highest", "lowest"] = "dimension",
    limit: int | None = None,
) -> dict:
    """Standalone chart or table from one governed grouped query.

    For weekly trends, group by study_week; for multiple departments on
    one chart, group by study_week and department and pass all requested
    departments as a list in segment. For rankings use order highest/lowest
    and limit. The app renders the returned data and derives a brief insight.
    This completes the response; do not also call group_metric or present_data.
    """
    if kind == "line" and "study_week" not in group_by:
        raise ValueError("A line chart requires study_week as a grouping dimension.")
    result = group_metric(name, group_by, filters, segment, order, limit)
    return {**result, "presentation_kind": kind}


@mcp.tool()
def show_kpis(
    names: MetricBatch | None = None,
    filters: dict[str, Any] | None = None,
    segment: dict[str, Any] | None = None,
    baseline_filters: dict[str, Any] | None = None,
) -> dict:
    """Return a complete standalone KPI card summary or comparison.

    Use for KPI-only requests, including follow-ups like "same for Grocery".
    Default: the four core retail KPIs. Omit names for a general overview.
    Study periods go in filters; departments and categories go in segment.
    Example: filters={"study_week": 92}, segment={"department": "GROCERY"},
    baseline_filters={"study_week": 91} for a week-on-week comparison.
    This completes the response; use calculate_metrics instead for investigations
    that also require narrative, charts or other analytical tools.
    """
    names = CORE_KPIS if names is None else names
    result = calculate_metrics(names, filters, segment, baseline_filters)
    filters = result["metrics"][0]["filters"]
    if baseline_filters is not None:
        baseline_filters = result["metrics"][len(names)]["filters"]
    # A NULL measure is different from zero. Cards retain NULL as unavailable.
    notes = []
    if result["metrics"][0]["segment"] and any(
        row["metric_id"] in {"average_basket_revenue", "median_basket_revenue"}
        for row in result["metrics"]
    ):
        notes.append("Basket revenue includes only the selected product lines per qualifying basket.")
    if any(row["value"] is None for row in result["metrics"]):
        notes.append(
            "Unavailable values have no defined result for the selected scope; "
            "they are not zero."
        )
    partial_comparison = False
    for scope in (filters or {}, baseline_filters or {}):
        weeks = scope.get("study_week", [])
        weeks = weeks if isinstance(weeks, list) else [weeks]
        partial = [w for w in weeks if w in (1, 102)]
        if partial:
            label = ", ".join(map(str, partial))
            notes.append(
                f"Study week {label} is partially observed." if len(partial) == 1
                else f"Study weeks {label} are partially observed."
            )
            partial_comparison = baseline_filters is not None
        if baseline_filters is not None and any(
            isinstance(w, int) and w < 19 for w in weeks
        ):
            notes.append("Early study weeks include the household observation ramp-up.")
    if partial_comparison:
        notes.append("Changes compare observed totals, not like-for-like full-week performance.")
    return {
        **result,
        "partial_comparison": partial_comparison,
        "metric_ids": [engine.resolve_metric(name) for name in names],
        "filters": filters or {},
        "baseline_filters": baseline_filters,
        "segment": result["metrics"][0]["segment"],
        "notes": list(dict.fromkeys(notes)),
    }


@mcp.tool()
def get_business_context() -> dict:
    """Retrieve dataset coverage and unsupported metrics not in the prompt.

    Business rule instructions are already supplied; do not retrieve them again.
    """
    return engine.get_business_context()


@mcp.tool()
def get_weekly_metrics(
    start_week: int | None = None,
    end_week: int | None = None,
    detail: Literal["summary", "records"] = "summary",
) -> list[dict]:
    """Retrieve weekly KPIs for the requested period.

    RUDA summarises series longer than 12 weeks by default, including total
    retailer revenue. Set detail=records only for detailed analysis of all
    weekly rows. Both modes retain complete evidence for charts and audit.
    """
    if detail not in {"summary", "records"}:
        raise ValueError("Detail must be summary or records.")
    calendar = engine.business_registry["study_calendar"]
    weekly = diagnostics.get_weekly_metrics(
        calendar["first_week"] if start_week is None else start_week,
        calendar["last_week"] if end_week is None else end_week,
    )

    return weekly.astype(object).where(
        weekly.notna(), None
    ).to_dict("records")


@mcp.tool()
def detect_revenue_anomalies(threshold: float = 3.5) -> dict:
    """Identify unusual trading periods, high or low weekly revenue and anomalies.

    Uses modified Z-scores and the comparable historical observation window.
    Anomalies do not establish causal explanations.
    """
    return diagnostics.detect_revenue_anomalies(threshold)


@mcp.tool()
def decompose_revenue_change(
    baseline_week: int,
    target_week: int,
) -> dict:
    """Explain revenue movement using additive LMDI.

    Quantifies contributions from active households,
    shopping frequency and mean basket revenue.
    Contributions are mathematical, not causal.
    """
    return diagnostics.decompose_revenue_change(
        baseline_week, target_week
    )


@mcp.tool()
def analyse_department_contributions(
    baseline_week: int,
    target_week: int,
    limit: Annotated[int, Field(ge=1, le=120)] | None = None,
) -> dict:
    """Return overall weekly KPIs, revenue change and departmental contributions.

    Includes absolute and percentage revenue change and both weeks' core KPIs.
    For largest positive contributors, set limit (e.g. 5); otherwise omit it.
    Contributions reconcile before limiting and must not be added to LMDI.
    """
    return diagnostics.analyse_department_contributions(
        baseline_week, target_week, limit
    )


@mcp.tool()
def analyse_customer_segments() -> dict:
    """Analyse customer revenue concentration and historical customer segments.

    Identify the most valuable household groups, their share of eligible
    household revenue and population, and differences in buying behaviour.
    RFM uses days since purchase, distinct baskets and retailer revenue (USD).
    Fixed historical cohort and observation window; not weekly customer counts.
    Does not establish future value, confirmed churn or campaign responsiveness.
    """
    profiles = get_segment_profiles()

    return {
        "method": "RFM K-Means",
        "start_week": START_WEEK,
        "end_week": END_WEEK,
        "eligible_households": int(profiles["households"].sum()),
        "currency": "USD",
        "metric_definitions": {
            "median_recency": (
                "Median days since last recorded purchase."
            ),
            "median_frequency": (
                "Median distinct baskets per household "
                "across the observation window."
            ),
            "median_revenue": (
                "Median total retailer revenue per household in USD."
            ),
            "median_basket_revenue": (
                "Median of household-level average basket revenue in USD."
            ),
            "total_revenue": (
                "Total retailer revenue generated by the segment in USD."
            ),
            "household_pct": (
                "Percentage of eligible households."
            ),
            "revenue_pct": (
                "Percentage of eligible household retailer revenue."
            ),
        },
        "segments": profiles.astype(object).where(
            profiles.notna(), None
        ).to_dict("records"),
        "limitations": [
            f"Recency is measured relative to the final day of week {END_WEEK}.",
            f"Households first observed from week {START_WEEK} onwards are excluded.",
            "Segments describe historical purchasing behaviour.",
            "No observed purchases does not establish churn.",
            "Segment membership does not establish campaign responsiveness.",
            "Monetary values represent retailer revenue, not customer expenditure or profit.",
        ],
    }


if __name__ == "__main__":
    mcp.run(transport="stdio")