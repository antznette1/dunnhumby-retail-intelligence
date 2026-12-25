# Module 05 — Building the Semantic Layer

The commercial director asks for the typical basket value.

One analyst reports $29.14, while another reports $17.07. Both calculations are mathematically correct, but the analysts have interpreted the business question differently.

As we introduce AI into our analytical application, we need consistent business definitions, approved relationships and documented analytical limitations.

A semantic layer provides a reusable representation of these definitions between the underlying data and the applications that consume it.

## 1. Establishing business definitions

Instead of defining revenue independently in a dashboard, notebook or AI agent, we establish a central metric registry.

Our initial [metric registry](../../semantic/metrics.yaml) contains 30 metrics covering:

| Business area | Example metrics |
|---|---|
| Financial performance | Retailer revenue, customer expenditure |
| Purchasing activity | Total baskets, active households |
| Basket behaviour | Mean and median basket revenue |
| Customer behaviour | Baskets per household, revenue per household |
| Product performance | Basket penetration, household penetration |
| Marketing activity | Campaign participation, coupon redemptions |
| Data coverage | Household demographic coverage, promotion match rate |

Each metric has a definition, calculation, analytical grain, supported context and relevant limitations.

### What does the business mean by revenue?

In Module 02, we established that retailer revenue and customer expenditure represent different financial concepts.

| Metric | Calculation | Historical value |
|---|---|---:|
| retailer_revenue | SUM(sales_value) | $8,057,463.08 |
| customer_expenditure | SUM(customer_expenditure) | $8,014,851.54 |

Registering these definitions centrally ensures that applications using the semantic layer calculate them consistently.

Neither measure represents profit.

### What does a typical basket mean?

The exploratory analysis in Module 04 showed that basket revenue is positively skewed.

| Business question | Registered metric | Value |
|---|---|---:|
| Average basket revenue | average_basket_revenue | $29.14 |
| Typical basket revenue | median_basket_revenue | $17.07 |

For this project, we associate typical basket revenue with the median because it is less influenced by exceptionally high-value baskets.

This is a documented business interpretation. Another organisation may use different terminology.

Metric aliases allow us to associate common business expressions with registered metrics without changing their calculations.

## 2. Which analytical relationships are permitted?

A category manager wants to understand Grocery revenue.

Answering this question requires a relationship between transactions and product information.

However, Module 02 demonstrated that technically valid joins can produce incorrect business results when table grain is ignored.

We register approved and restricted relationships in [relationships.yaml](../../semantic/relationships.yaml).

| Relationship | Decision |
|---|---|
| Transactions to product dimension | Approved |
| Transactions to household dimension | Approved |
| Transactions to aggregated promotion view | Approved |
| Transactions directly to detailed promotion configurations | Restricted |
| Coupon redemptions directly to eligible products | Restricted |

These decisions reflect the business measures we need to preserve.

The semantic engine uses approved relationships when constructing metric queries.

## 3. How should filtered metrics behave?

The commercial team wants to calculate Grocery revenue in study week 92.

The metric remains retailer revenue. We change its analytical scope using a study week filter and department segment.

This allows us to reuse the same metric definition across different business questions.

However, filtering can change the interpretation of some measures.

Average basket revenue filtered to Grocery represents Grocery revenue per qualifying basket. It does not represent the total value of those baskets across all departments.

### Basket penetration

A category manager asks what proportion of shopping baskets contain Grocery products.

For this project:

Basket penetration = Distinct baskets containing the selected segment / Distinct baskets in the eligible population

The numerator includes the selected segment. The denominator retains the relevant period and population filters but excludes the segment restriction.

Applying the Grocery restriction to both numerator and denominator would incorrectly produce 100% penetration.

The semantic definition must therefore specify the analytical context as well as the mathematical calculation.

## 4. What should the system refuse to calculate?

The business may request measures that the available data cannot support.

We document these limitations in [business_rules.yaml](../../semantic/business_rules.yaml).

| Requested measure | Limitation |
|---|---|
| Profit margin | Product costs are unavailable |
| Campaign ROI | Campaign costs and attributable returns are unavailable |
| Confirmed customer churn | Purchasing inactivity does not establish churn |
| True customer lifetime value | Future lifetime value cannot be established from the available information |
| Causal promotional uplift | Observational relationships do not establish causation |
| Redemption rate per issued coupon | Household-level coupon issuance quantities are unavailable |

The application should explain these limitations rather than inventing calculations or substituting unrelated metrics.

## 5. How we built the semantic layer

We build a lightweight semantic layer using YAML, Python and DuckDB.

The business definitions are stored separately from the code responsible for executing them.

| Component | Responsibility |
|---|---|
| [metrics.yaml](../../semantic/metrics.yaml) | Metric definitions, calculations, aliases and supported filters |
| [relationships.yaml](../../semantic/relationships.yaml) | Approved and restricted analytical relationships |
| [business_rules.yaml](../../semantic/business_rules.yaml) | Business assumptions, limitations and unsupported measures |
| [semantic_engine.py](../../src/semantic_engine.py) | Metric resolution, validation, SQL generation and execution |
| DuckDB | Analytical query execution |

### Architecture

```mermaid id="semanticarchitecture"
flowchart TD
    A[Business metric request] --> B[Semantic engine]
    C[Metric definitions] --> B
    D[Relationship definitions] --> B
    E[Business rules] --> B
    B --> F[Validated SQL]
    F --> G[DuckDB]
    G --> H[Metric result and context]
```

When a metric is requested, the engine:

1. Resolves the requested name to a registered metric.
2. Retrieves the calculation and supported analytical context.
3. Validates filters and selects approved relationships.
4. Generates parameterised SQL.
5. Executes the query using a read-only DuckDB connection.
6. Returns the result alongside its definition and limitations.

The business rules registry also provides context for downstream AI applications. Not every business rule is automatically enforced by the SQL engine.

### Why build our own semantic layer?

Our project uses a fixed historical dataset, a local DuckDB warehouse and an initial registry of 30 metrics.

Building a lightweight implementation allows us to understand how metric resolution, relationship selection, filtering and SQL generation work without introducing another platform.

It also gives us control over the analytical interface that our AI agent will consume.

The trade-off is that we are responsible for maintaining the query engine, metric definitions, validation rules and security controls.

## 6. What other tools could we use?

A custom implementation is not necessary for every project.

Several existing platforms provide semantic modelling and governed metric capabilities.

| Tool | Approach |
|---|---|
| [dbt Semantic Layer / MetricFlow](https://docs.getdbt.com/docs/use-dbt-semantic-layer/dbt-sl) | Reusable metrics, entities and semantic models |
| [Cube](https://cube.dev/) | Semantic modelling, query APIs, caching and access controls |
| [Wren AI](https://getwren.ai/) | Semantic modelling for natural-language data querying |
| [Looker / LookML](https://cloud.google.com/looker) | Governed dimensions, measures and relationships |
| [Power BI / Microsoft Fabric](https://www.microsoft.com/en-us/microsoft-fabric) | Semantic models, relationships and DAX measures |
| [Databricks](https://www.databricks.com/) | Centralised metric definitions through Unity Catalog metric views |

The appropriate choice depends on the existing data platform, governance requirements, deployment model and maintenance capacity.

An organisation already using a mature semantic platform may have little reason to build a custom engine.

Our implementation is designed around the learning objectives and requirements of this project.

## 7. Using the semantic layer

From the project root, retrieve the available metric definitions:

```bash id="semanticlist"
uv run python -c "from src.semantic_engine import SemanticEngine; print(SemanticEngine().list_metrics())"
```

Calculate total retailer revenue:

```bash id="semanticrevenue"
uv run python -c "from src.semantic_engine import SemanticEngine; print(SemanticEngine().execute_metric('retailer_revenue'))"
```

Expected metric value:

$8,057,463.08

Calculate Grocery revenue in study week 92:

```bash id="semanticfiltered"
uv run python -c "from src.semantic_engine import SemanticEngine; print(SemanticEngine().execute_metric('retailer_revenue', filters={'study_week': 92}, segment={'department': 'GROCERY'}))"
```

Expected metric value:

$56,043.66

Calculate Grocery basket penetration across the dataset:

```bash id="semanticpenetration"
uv run python -c "from src.semantic_engine import SemanticEngine; print(SemanticEngine().execute_metric('basket_penetration', segment={'department': 'GROCERY'}))"
```

Expected basket penetration: approximately 77.91%.

These examples demonstrate how the same engine supports different business questions through registered metrics, filters and segments.

The semantic layer works independently of an AI model. No language model API key is required.

Later modules will expose these analytical capabilities through MCP and allow an AI agent to consume them.

## 8. Testing the semantic layer

```bash id="semantictests"
uv run pytest tests/test_semantic_engine.py -q
```

The tests cover:

- Metric calculations and financial accuracy.
- Metric name and alias resolution.
- Supported filters and segments.
- Approved analytical relationships.
- Penetration denominator logic.
- Unsupported metrics and invalid requests.

During development, all 57 semantic engine tests passed.

These tests establish whether the implementation follows the registered definitions. They do not independently prove that the underlying business assumptions are correct.

If a business definition changes, both the registry and its associated tests should be reviewed.

## Next

We now have a consistent way to calculate and interpret business metrics.

The next step is to investigate unusual revenue performance and quantify the contributions of different revenue drivers using statistical methods.

[Module 06 — Statistical Analysis](../06_statistical_analysis/)

[Return to the project roadmap](../../README.md)
