"""Governed semantic engine for retail intelligence.

The semantic engine provides a consistent interface
between business metric definitions, analytical data
and downstream AI applications.
"""

from pathlib import Path
from typing import Any

import duckdb
import yaml

from src.scopes import TEXT_SEGMENTS, normalise_segment


# Resolve project paths independently of the
# current working directory.
PROJECT_ROOT = Path(__file__).resolve().parents[1]

SEMANTIC_PATH = PROJECT_ROOT / "semantic"

DATABASE_PATH = (
    PROJECT_ROOT / "data" / "warehouse" / "retail.duckdb"
)


# Approved grouped transaction dimensions. Values are trusted SQL expressions,
# not SQL supplied by the agent.
GROUP_DIMENSIONS = {
    "study_week": "t.study_week",
    "store_id": "t.store_id",
    **{field: f"UPPER(TRIM(pr.{field}))" for field in sorted(TEXT_SEGMENTS)},
}
MAX_GROUP_ROWS = 120


class SemanticEngine:
    """Load and resolve governed retail business metrics."""

    def __init__(
        self,
        semantic_path: Path = SEMANTIC_PATH,
        database_path: Path = DATABASE_PATH,
    ) -> None:

        self.semantic_path = Path(semantic_path)
        self.database_path = Path(database_path)

        # Load semantic configuration.
        self.metric_registry = self.load_registry(
            "metrics.yaml"
        )

        self.relationship_registry = self.load_registry(
            "relationships.yaml"
        )

        self.business_registry = self.load_registry(
            "business_rules.yaml"
        )

        # Extract individual configuration sections.
        self.metrics = self.metric_registry["metrics"]

        self.relationships = (
            self.relationship_registry["relationships"]
        )

        self.restricted_relationships = (
            self.relationship_registry["restricted_relationships"]
        )

        self.business_rules = self.business_registry["rules"]

        self.unsupported_metrics = (
            self.business_registry["unsupported_metrics"]
        )

        # Build a lookup index for names and aliases.
        self.metric_index = self._build_metric_index()

    def load_registry(
        self,
        filename: str,
    ) -> dict[str, Any]:
        """Load a YAML configuration file."""

        file_path = self.semantic_path / filename

        if not file_path.is_file():
            raise FileNotFoundError(
                f"Semantic configuration not found: {file_path}"
            )

        with file_path.open(
            "r",
            encoding="utf-8",
        ) as file:

            registry = yaml.safe_load(file)

        if not isinstance(registry, dict):
            raise ValueError(
                f"Invalid semantic configuration: {filename}"
            )

        return registry

    @staticmethod
    def _normalise_name(name: str) -> str:
        """Standardise metric names for consistent lookup."""

        return " ".join(
            name.strip()
            .lower()
            .replace("_", " ")
            .replace("-", " ")
            .split()
        )

    def _build_metric_index(self) -> dict[str, str]:
        """Index metric identifiers, labels and aliases.

        Reject ambiguous aliases rather than silently
        assigning them to the wrong business metric.
        """

        index = {}

        for metric_id, definition in self.metrics.items():

            names = [
                metric_id,
                definition["label"],
                *definition.get("aliases", [])
            ]

            for name in names:

                normalised = self._normalise_name(name)

                existing = index.get(normalised)

                if existing and existing != metric_id:
                    raise ValueError(
                        f"Ambiguous metric alias: {name!r}. "
                        f"Matches {existing!r} and "
                        f"{metric_id!r}."
                    )

                index[normalised] = metric_id

        return index

    def list_metrics(self) -> list[dict[str, Any]]:
        """Return the available business metric catalogue."""

        return [
            {
                "metric_id": metric_id,
                "label": definition["label"],
                "description": definition["description"].strip(),
                "grain": definition["grain"],
                "aggregation": definition["aggregation"],
                "unit": definition["unit"],
            }
            for metric_id, definition in self.metrics.items()
        ]

    def resolve_metric(self, name: str) -> str:
        """Resolve a metric identifier, label or alias."""

        normalised = self._normalise_name(name)

        # Explicitly identify unsupported business metrics.
        for metric_id, details in self.unsupported_metrics.items():

            if normalised == self._normalise_name(metric_id):

                raise ValueError(
                    f"Unsupported metric: {name}. "
                    f"Reason: {details['reason']} "
                    f"Alternative: {details['alternative']}"
                )

        if normalised not in self.metric_index:

            raise ValueError(
                f"Unknown metric: {name!r}. "
                "Use list_metrics() to discover "
                "available business metrics."
            )

        return self.metric_index[normalised]

    def get_metric_definition(
        self,
        name: str,
    ) -> dict[str, Any]:
        """Retrieve the complete governed metric definition."""

        metric_id = self.resolve_metric(name)

        return {
            "metric_id": metric_id,
            **self.metrics[metric_id],
        }

    def get_business_context(self) -> dict[str, Any]:
        """Return dataset context and analytical business rules."""

        return {
            "dataset": self.business_registry["dataset"],
            "study_calendar": (
                self.business_registry["study_calendar"]
            ),
            "rules": self.business_rules,
            "unsupported_metrics": self.unsupported_metrics,
        }
    def _build_query_context(
        self,
        definition: dict[str, Any],
        filters: dict[str, Any],
        segment: dict[str, Any],
        group_by: tuple[str, ...] = (),
    ) -> tuple[str, str, list]:
        """Build approved joins and parameterised filters."""

        source = definition["source"]

        # Only explicitly supported sources can be queried.
        supported_sources = {
            "mart.fact_transaction",
            "mart.fact_campaign_participation",
            "mart.fact_coupon_redemption",
            "mart.mart_household_campaign",
        }

        if source not in supported_sources:
            raise ValueError(
                f"Unsupported metric source: {source}"
            )

        # Map approved relationship names to SQL aliases.
        relationship_aliases = {
            "transaction_product": "pr",
            "transaction_household": "h",
            "transaction_store": "s",
            "transaction_study_day": "d",
            "transaction_study_week": "w",
            "transaction_promotion": "p",
            "redemption_coupon": "c",
            "redemption_household": "h",
            "redemption_campaign": "ca",
            "participation_campaign": "ca",
            "participation_household": "h",
        }

        # Filters are restricted to known analytical fields.
        # Each source has its own supported filter scope.
        source_fields = {
            "mart.fact_transaction": {
                "study_week": "t.study_week",
                "study_day": "t.study_day",
                "household_key": "t.household_key",
                "store_id": "t.store_id",
            },
            "mart.fact_campaign_participation": {
                "campaign_id": "t.campaign_id",
                "household_key": "t.household_key",
            },
            "mart.fact_coupon_redemption": {
                "campaign_id": "t.campaign_id",
                "household_key": "t.household_key",
                "redemption_day": "t.redemption_day",
                "coupon_upc": "t.coupon_upc",
            },
            "mart.mart_household_campaign": {
                "campaign_id": "t.campaign_id",
                "campaign_type": "t.campaign_type",
                "household_key": "t.household_key",
            },
        }

        # Product segments are supported for transaction metrics.
        segment_fields = {
            "product_id": "t.product_id",
            "department": "pr.department",
            "brand": "pr.brand",
            "commodity_desc": "pr.commodity_desc",
            "sub_commodity_desc": "pr.sub_commodity_desc",
        }

        required_relationships = list(
            definition.get("required_relationships", [])
        )

        if segment:

            if source != "mart.fact_transaction":
                raise ValueError(
                    "Product segments are supported only "
                    "for transaction metrics."
                )

            for field in segment:

                if field not in segment_fields:
                    raise ValueError(
                        f"Unsupported segment: {field}"
                    )

                if (
                    field != "product_id"
                    and "transaction_product"
                    not in required_relationships
                ):
                    required_relationships.append(
                        "transaction_product"
                    )

        # Grouping by product attributes uses the same validated relationship.
        if TEXT_SEGMENTS.intersection(group_by):
            if source != "mart.fact_transaction":
                raise ValueError("Product grouping requires transaction metrics.")
            required_relationships.append("transaction_product")

        # Construct joins using the relationship registry.
        from_clause = f"FROM {source} t"

        for relationship_name in dict.fromkeys(
            required_relationships
        ):

            if relationship_name not in self.relationships:
                raise ValueError(
                    f"Unapproved relationship: "
                    f"{relationship_name}"
                )

            relationship = self.relationships[
                relationship_name
            ]

            if relationship["left_table"] != source:
                raise ValueError(
                    "Relationship does not match metric source."
                )

            if relationship["cardinality"] != "many_to_one":
                raise ValueError(
                    "Unsafe relationship cardinality."
                )

            if relationship["join_type"] != "left":
                raise ValueError(
                    "Unsupported relationship join type."
                )

            alias = relationship_aliases[
                relationship_name
            ]

            conditions = [
                f"t.{key['left']} = "
                f"{alias}.{key['right']}"
                for key in relationship["keys"]
            ]

            join_condition = " AND ".join(conditions)

            from_clause += (
                f"\nLEFT JOIN "
                f"{relationship['right_table']} {alias}"
                f"\nON {join_condition}"
            )

        # Build parameterised WHERE conditions.
        conditions = []
        parameters = []

        def add_filter(column: str, value: Any) -> None:
            """Add an equality or list-membership filter."""

            if value is None:
                raise ValueError(
                    "NULL filter values are not supported."
                )

            if isinstance(value, (list, tuple)):

                if not value or any(v is None for v in value):
                    raise ValueError(
                        "Filter lists must contain non-null values."
                    )

                placeholders = ", ".join(
                    "?" for _ in value
                )

                conditions.append(
                    f"{column} IN ({placeholders})"
                )

                parameters.extend(value)

            else:

                conditions.append(f"{column} = ?")
                parameters.append(value)

        for field, value in filters.items():

            if field not in source_fields[source]:
                raise ValueError(
                    f"Unsupported filter {field!r} "
                    f"for source {source}."
                )

            add_filter(
                source_fields[source][field],
                value
            )

        for field, value in segment.items():

            column = segment_fields[field]
            if field in TEXT_SEGMENTS:
                column = f"UPPER(TRIM({column}))"
            add_filter(column, value)

        where_clause = ""

        if conditions:
            where_clause = (
                "WHERE " + " AND ".join(conditions)
            )

        return from_clause, where_clause, parameters

    def compile_metric(
        self,
        name: str,
        filters: dict[str, Any] | None = None,
        segment: dict[str, Any] | None = None,
    ) -> tuple[str, list]:
        """Compile a governed metric into parameterised SQL."""

        definition = self.get_metric_definition(name)

        filters = filters or {}
        segment = normalise_segment(segment)

        from_clause, where_clause, parameters = (
            self._build_query_context(
                definition,
                filters,
                segment
            )
        )

        aggregation = definition["aggregation"]

        # Contextual ratios require separate numerator
        # and denominator populations.
        if aggregation == "contextual_ratio":

            if not segment:
                raise ValueError(
                    "This metric requires a product segment."
                )

            denominator_from, denominator_where, denominator_params = (
                self._build_query_context(
                    definition,
                    filters,
                    {}
                )
            )

            sql = f"""
                WITH numerator AS (

                    SELECT
                        {definition['numerator']} AS value

                    {from_clause}
                    {where_clause}

                ),

                denominator AS (

                    SELECT
                        {definition['denominator']} AS value

                    {denominator_from}
                    {denominator_where}

                )

                SELECT
                    {definition['scale']} * 1.0
                    * n.value / NULLIF(d.value, 0)
                    AS metric_value

                FROM numerator n

                CROSS JOIN denominator d
            """

            return sql, parameters + denominator_params

        # Basket and household distribution metrics
        # require an intermediate aggregation.
        if "pre_aggregation" in definition:

            pre = definition["pre_aggregation"]

            group_by = ", ".join(
                pre["group_by"]
            )

            sql = f"""
                WITH metric_base AS (

                    SELECT
                        {group_by},

                        {pre['expression']}
                            AS {pre['output_column']}

                    {from_clause}
                    {where_clause}

                    GROUP BY {group_by}

                )

                SELECT
                    {definition['expression']}
                        AS metric_value

                FROM metric_base
            """

        else:

            # Standard aggregate metrics.
            sql = f"""
                SELECT
                    {definition['expression']}
                        AS metric_value

                {from_clause}
                {where_clause}
            """

        return sql, parameters

    def compile_metrics(
        self,
        names: list[str],
        filters: dict[str, Any] | None = None,
        segment: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Combine compatible governed aggregates, without changing metric grain.

        Contextual ratios and pre-aggregated distributions retain their own
        query plans. Every expression comes from the metric registry.
        """
        if not names:
            raise ValueError("Select at least one metric.")
        definitions = [self.get_metric_definition(name) for name in names]
        ids = [definition["metric_id"] for definition in definitions]
        if len(ids) != len(set(ids)):
            raise ValueError("Metric names must be distinct.")
        filters, segment = filters or {}, normalise_segment(segment)
        groups = {}
        queries = []

        for definition in definitions:
            metric_id = definition["metric_id"]
            if "pre_aggregation" in definition or definition["aggregation"] == "contextual_ratio":
                sql, params = self.compile_metric(metric_id, filters, segment)
                queries.append({"metric_ids": [metric_id], "sql": sql, "parameters": params})
                continue

            from_clause, where_clause, params = self._build_query_context(
                definition, filters, segment
            )
            # Same source and approved joins imply the same population and
            # grain. Only aggregate expressions that share the context are combined.
            key = (from_clause, where_clause, tuple(params))
            groups.setdefault(key, []).append(definition)

        for (from_clause, where_clause, params), group in groups.items():
            metric_ids = [definition["metric_id"] for definition in group]
            if len(group) == 1:
                sql, parameters = self.compile_metric(metric_ids[0], filters, segment)
            else:
                expressions = ",\n    ".join(
                    f"{definition['expression']} AS metric_{index}"
                    for index, definition in enumerate(group)
                )
                sql = f"SELECT\n    {expressions}\n{from_clause}\n{where_clause}"
                parameters = list(params)
            queries.append({"metric_ids": metric_ids, "sql": sql, "parameters": parameters})
        return queries

    def compile_grouped_metric(
        self,
        name: str,
        group_by: list[str],
        filters: dict[str, Any] | None = None,
        segment: dict[str, Any] | None = None,
        order: str = "dimension",
        limit: int | None = None,
    ) -> tuple[str, list]:
        """Compile a bounded grouped query from registered metric definitions."""
        if not 1 <= len(group_by) <= 2 or len(set(group_by)) != len(group_by):
            raise ValueError("Select one or two distinct grouping dimensions.")
        if any(field not in GROUP_DIMENSIONS for field in group_by):
            raise ValueError(f"Unsupported grouping dimension. Use {', '.join(GROUP_DIMENSIONS)}.")
        if order not in {"dimension", "highest", "lowest"}:
            raise ValueError("Order must be dimension, highest or lowest.")
        if limit is not None and (
            type(limit) is not int or not 1 <= limit <= MAX_GROUP_ROWS
        ):
            raise ValueError(f"Limit must be between 1 and {MAX_GROUP_ROWS}.")

        definition = self.get_metric_definition(name)
        metric_id = definition["metric_id"]
        if definition["source"] != "mart.fact_transaction":
            raise ValueError("Grouped queries currently support transaction metrics only.")
        if definition["aggregation"] == "contextual_ratio":
            raise ValueError("Grouped contextual ratios require a separate governed denominator.")

        from_clause, where_clause, params = self._build_query_context(
            definition, filters or {}, normalise_segment(segment), tuple(group_by)
        )
        dimensions = ", ".join(group_by)
        keys = ", ".join(GROUP_DIMENSIONS[field] for field in group_by)
        selected = ", ".join(
            f"{GROUP_DIMENSIONS[field]} AS {field}" for field in group_by
        )
        expression = definition["expression"]

        if "pre_aggregation" in definition:
            # A basket/household statistic must first be calculated at the
            # registered grain inside each group, not from transaction lines.
            pre = definition["pre_aggregation"]
            grain = ", ".join(pre["group_by"])
            sql = f"""
                WITH metric_base AS (
                    SELECT {selected}, {grain},
                           {pre['expression']} AS {pre['output_column']}
                    {from_clause}
                    {where_clause}
                    GROUP BY {keys}, {grain}
                )
            """
            grouped = f"""
                SELECT {dimensions}, {expression} AS {metric_id}
                FROM metric_base
                GROUP BY {dimensions}
            """
        else:
            sql = ""
            grouped = f"""
                SELECT {selected}, {expression} AS {metric_id}
                {from_clause}
                {where_clause}
                GROUP BY {keys}
            """

        ordering = dimensions
        if order != "dimension":
            direction = "DESC" if order == "highest" else "ASC"
            ordering = f"{metric_id} {direction} NULLS LAST, {dimensions}"

        sql += f"""
            SELECT *, COUNT(*) OVER () AS total_groups
            FROM ({grouped}) grouped
            ORDER BY {ordering}
            LIMIT ?
        """
        # Fetch one extra row only for unbounded group requests, to detect
        # oversized results. Never silently truncate an all-groups request.
        return sql, [*params, limit if limit is not None else MAX_GROUP_ROWS + 1]

    def execute_grouped_metric(
        self,
        name: str,
        group_by: list[str],
        filters: dict[str, Any] | None = None,
        segment: dict[str, Any] | None = None,
        order: str = "dimension",
        limit: int | None = None,
    ) -> dict[str, Any]:
        """Retrieve observed groups, retaining metric grain and scope."""
        filters, segment = filters or {}, normalise_segment(segment)
        definition = self.get_metric_definition(name)
        metric_id = definition["metric_id"]
        sql, params = self.compile_grouped_metric(
            metric_id, group_by, filters, segment, order, limit
        )
        if not self.database_path.is_file():
            raise FileNotFoundError(f"Warehouse not found: {self.database_path}")

        with duckdb.connect(
            str(self.database_path), read_only=True,
            config={"enable_external_access": "false"},
        ) as conn:
            self._validate_segment(conn, segment)
            values = conn.execute(sql, params).fetchall()

        total_groups = values[0][-1] if values else 0
        if limit is None and total_groups > MAX_GROUP_ROWS:
            raise ValueError(
                f"Result contains {total_groups} groups. Narrow the scope or "
                f"request an explicit limit of up to {MAX_GROUP_ROWS} groups."
            )
        rows = [dict(zip([*group_by, metric_id], row[:-1])) for row in values]
        notes = []
        if total_groups > len(rows):
            notes.append(f"Showing {len(rows)} of {total_groups} observed groups ({order} order).")
        if not rows:
            notes.append("No observed transaction groups match this scope.")
        if any(row[field] is None for row in rows for field in group_by):
            notes.append("Missing dimension labels are retained as an unknown group.")
        if not definition.get("additive", False):
            notes.append("Non-additive metric: do not sum group values to calculate the overall result.")
        if (segment or TEXT_SEGMENTS.intersection(group_by)) and (
            definition["grain"] in {"basket", "household"}
            and definition["unit"] == "USD"
        ):
            notes.append("Monetary values include only selected product lines within each group.")
        if "study_week" in group_by or "study_week" in filters:
            weeks = filters.get("study_week", [])
            weeks = weeks if isinstance(weeks, (list, tuple)) else [weeks]
            if "study_week" in group_by:
                weeks = [*weeks, *(row["study_week"] for row in rows)]
            for partial in self.business_registry["study_calendar"]["partial_weeks"]:
                if partial["study_week"] in weeks:
                    notes.append(
                        f"Study week {partial['study_week']} is partially observed "
                        f"({partial['observed_days']} days)."
                    )
            if any(isinstance(week, int) and week < 19 for week in weeks):
                notes.append("Weeks 1–18 include the observation ramp-up.")

        return {
            "metric_id": metric_id, "label": definition["label"],
            "unit": definition["unit"], "group_by": group_by,
            "filters": filters, "segment": segment, "order": order,
            "limit": limit, "total_groups": total_groups,
            "rows": rows, "notes": notes, "sql": sql.strip(), "parameters": params,
        }

    def _validate_segment(self, conn, segment):
        """Reject unknown text labels rather than reporting false zeroes."""
        for field, selected in segment.items():
            if field not in TEXT_SEGMENTS:
                continue
            values = selected if isinstance(selected, list) else [selected]
            placeholders = ", ".join("?" for _ in values)
            found = {
                row[0] for row in conn.execute(
                    f"SELECT DISTINCT UPPER(TRIM({field})) "
                    f"FROM mart.dim_product "
                    f"WHERE UPPER(TRIM({field})) IN ({placeholders})",
                    values,
                ).fetchall()
            }
            unknown = set(values) - found
            if unknown:
                raise ValueError(f"Unknown {field}: {', '.join(sorted(unknown))}.")

    def execute_metrics(
        self,
        names: list[str],
        filters: dict[str, Any] | None = None,
        segment: dict[str, Any] | None = None,
    ) -> list[dict[str, Any]]:
        """Execute compatible metrics together using one read-only connection."""
        filters, segment = filters or {}, normalise_segment(segment)
        ids = [self.resolve_metric(name) for name in names]
        queries = self.compile_metrics(ids, filters, segment)
        if not self.database_path.is_file():
            raise FileNotFoundError(f"Warehouse not found: {self.database_path}")

        results = {}
        with duckdb.connect(
            str(self.database_path),
            read_only=True,
            config={"enable_external_access": "false"},
        ) as conn:
            self._validate_segment(conn, segment)
            for query in queries:
                values = conn.execute(query["sql"], query["parameters"]).fetchone()
                for metric_id, value in zip(query["metric_ids"], values):
                    definition = self.metrics[metric_id]
                    results[metric_id] = {
                        "metric_id": metric_id,
                        "label": definition["label"],
                        "value": value,
                        "unit": definition["unit"],
                        "grain": definition["grain"],
                        "description": definition["description"].strip(),
                        "filters": filters,
                        "segment": segment,
                        "limitations": definition.get("limitations", []),
                        "sql": query["sql"].strip(),
                    }
        return [results[metric_id] for metric_id in ids]

    def execute_metric(
        self,
        name: str,
        filters: dict[str, Any] | None = None,
        segment: dict[str, Any] | None = None,
    ) -> dict[str, Any]:
        """Execute one governed metric through the same read-only pipeline."""
        return self.execute_metrics([name], filters, segment)[0]


if __name__ == "__main__":

    engine = SemanticEngine()

    print("Semantic engine initialised successfully.")
    print(f"Available metrics: {len(engine.metrics)}")

    test_requests = [

        # Standard aggregation.
        {
            "name": "revenue",
        },

        # Filtered aggregation.
        {
            "name": "revenue",
            "filters": {"study_week": 92},
        },

        # Median with basket pre-aggregation.
        {
            "name": "typical basket value",
        },

        # Product dimension relationship.
        {
            "name": "revenue",
            "segment": {"department": "GROCERY"},
        },

        # Contextual ratio.
        {
            "name": "basket penetration",
            "segment": {"department": "GROCERY"},
        },

        # Required household relationship.
        {
            "name": "demographic coverage",
        },

        # Required promotion relationship.
        {
            "name": "promotion data coverage",
        },

        # Different fact table.
        {
            "name": "coupon redemptions",
        },

    ]

    print("\nSEMANTIC METRIC EXECUTION")
    print("-" * 75)

    for request in test_requests:

        result = engine.execute_metric(**request)

        value = result["value"]

        formatted_value = (
            f"{value:,.2f}"
            if value is not None
            else "No result"
        )

        print(
            f"{result['label']}: "
            f"{formatted_value} "
            f"{result['unit']}"
        )

        if result["filters"]:
            print(f"  Filters: {result['filters']}")

        if result["segment"]:
            print(f"  Segment: {result['segment']}")