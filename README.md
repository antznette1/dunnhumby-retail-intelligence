# From Data to AI: RUDA the Analyst

**An end-to-end retail intelligence project, from raw transactional data to a governed conversational analytics application.**

RUDA the Analyst enables commercial and marketing teams to explore retail performance using natural language. It combines data engineering, SQL analytics, statistical methods, machine learning and AI engineering in one application.

The project uses the original Dunnhumby Complete Journey dataset. Rather than starting with a language model, we start with business requirements, validate the data, define the metrics and build analytical tools. The AI layer then uses those tools to investigate questions and present evidence-based findings.

This repository is both a working application and a practical learning resource. You can build the entire system or work through individual modules.

## What RUDA can do

| Capability | Example business request |
|---|---|
| KPI summaries and comparisons | How did Grocery perform in week 92 compared with week 91? |
| Revenue trends | Plot Grocery and Produce revenue from weeks 89 to 92 on the same chart. |
| Department analysis | Rank the top five departments by retailer revenue. |
| Revenue diagnostics | What contributed to the revenue increase in week 92? |
| Anomaly detection | Which trading weeks were statistically unusual? |
| Customer segmentation | Which customers contribute most to revenue, and how does their purchasing behaviour differ? |
| Commercial briefings | I'm preparing the week 92 trading review. Summarise performance and highlight the key departmental contributions. |
| Analytical limitations | Do we have enough evidence to attribute the revenue increase to promotions? |

RUDA supports follow-up questions, interactive KPI cards, comparative KPI cards, tables and charts. Users can combine several business questions in one request instead of having to specify individual tools, metrics or SQL queries.

The application also reports execution evidence, model calls, token usage, provider-reported prompt-cache usage and latency in developer mode.

## The data and the business context

The original historical dataset contains eight source tables covering household purchases, products, promotions, campaigns, coupon redemptions and available household demographics.

| Dataset characteristic | Value |
|---|---:|
| Observed households | 2,500 |
| Transaction line records | 2,595,732 |
| Distinct baskets | 276,484 |
| Promotion configuration records | 36,786,524 |
| Observed study weeks | 102 |
| Total observed retailer revenue | $8,057,463.08 |

These figures describe the observed household population, not the retailer's entire business.

The project includes a versioned [historical baseline](config/historical_baseline.json) against which ingestion, transformations and analytical models are validated.

### Example findings

- **Revenue diagnostics:** Week 92 generated $113,192.87 in retailer revenue, an increase of 30.2% from week 91. Additive LMDI decomposition separates the contribution of active households, shopping frequency and average basket revenue.
- **Department performance:** Grocery contributed $12,010.23, or 45.7%, of the week 92 revenue increase.
- **Customer concentration:** High-value frequent shoppers represent 36.73% of eligible households and generate 71.49% of eligible-household revenue in the segmentation window (weeks 19–101).

These are distinct analytical perspectives. Mathematical contributions, statistical anomalies and purchasing behaviour do not establish causality.

## System architecture

```mermaid
flowchart TD
    U["Business user"] --> UI["Streamlit application / CLI"]
    UI --> R{"Investigation routing"}
    R --> D["Direct KPI execution"]
    R --> C["Conversational agent"]
    R --> P["Structured investigation planner"]
    D --> T["Governed MCP tools"]
    C --> T
    P --> T
    T --> S["Semantic layer"]
    T --> A["Statistical diagnostics and RFM segmentation"]
    S --> W[("DuckDB analytical models")]
    A --> W
    RAW["Source CSVs"] --> ING["Raw schema"]
    ING --> STG["Validated staging"]
    STG --> W
    T --> E["Verified analytical evidence"]
    E --> V["Response and presentation validation"]
    V --> O["Findings, KPI cards, tables and charts"]
    O --> UI
```

The architecture separates analytical execution from language-model reasoning. Metric definitions, aggregation logic, supported dimensions and business rules are maintained outside the model.

### How investigations are executed

RUDA uses three execution routes:

| Route | Purpose |
|---|---|
| Direct | Known actions such as the preset retail overview retrieve governed KPIs without a model call. |
| Conversational | Flexible questions and follow-ups use a tool-calling agent with bounded conversation history. |
| Planned | Eligible multi-part investigations use structured planning, validated queries, shared evidence and response synthesis. Independent analytical requests can execute in parallel. |

The planned route can answer a suitable investigation in two model calls: one to plan the investigation and one to synthesise its evidence. Complex or unsupported plans may use the conversational route instead.

Batch metric retrieval reduces repeated database access. Shared analytical queries can support multiple requirements. Model-facing tool responses are compacted where appropriate, while full structured evidence remains available for presentations and auditing.

## Choose your learning module

The modules follow the same journey used to design and build RUDA.

| Module | Topic | Implementation status |
|---|---|---|
| [01](learning/01_business_requirements/) | Business requirements and project scoping | Scope defined |
| [02](learning/02_data_engineering/) | Data ingestion and engineering | Implemented |
| [03](learning/03_data_quality/) | Data quality and testing | Implemented |
| [04](learning/04_exploratory_analysis/) | Exploratory data analysis | Implemented |
| [05](learning/05_semantic_layer/) | Semantic layers and governed metrics | Implemented |
| [06](learning/06_statistical_analysis/) | Statistical and diagnostic analytics | Implemented |
| [07](learning/07_unsupervised_learning/) | Unsupervised learning and customer segmentation | Implemented |
| 08 | Predictive analytics | Planned |
| [09](learning/09_mcp/) | Model Context Protocol (MCP) | Implemented |
| [10](learning/10_ai_agents/) | AI agents, tool calling and investigation planning | Implemented |
| [11](learning/11_ai_evaluation/) | AI evaluation and LLM-as-a-judge | Implemented |
| [12](learning/12_ai_security/) | AI security and guardrails | Core controls implemented; further hardening planned |
| [13](learning/13_conversational_ai/) | Conversational AI and context management | Implemented (session-based) |
| [14](learning/14_application/) | AI application development | Working local application |
| [15](learning/15_deployment/) | Deployment and monitoring | Planned |

Implementation status refers to the underlying technical capability. Learning guides, exercises and explanations are being developed progressively.

### Choose your learning path

| Learning path | Recommended modules |
|---|---|
| Data Analyst | 01–06, 11, 14 |
| Data Engineer | 02, 03, 05, 09 |
| Data Scientist | 04, 05, 06, 07, 08 (planned), 11 |
| AI Engineer | 05, 09–14 |
| End-to-end Data and AI Developer | All modules |

## Technology stack

| Area | Technology |
|---|---|
| Warehouse | DuckDB |
| Data ingestion and transformation | Python, SQL |
| Data analysis | Pandas, NumPy |
| Statistical analysis | SciPy, additive LMDI |
| Machine learning | Scikit-learn (RFM K-means segmentation) |
| Visualisation | Plotly |
| Semantic layer | YAML, Python |
| AI orchestration | LangChain, LangGraph |
| Tool integration | MCP (FastMCP) |
| Language models | OpenAI, Google Gemini |
| Evaluation | Pytest, deterministic checks, LLM-as-a-judge |
| Application | Streamlit |
| Dependency management | uv |
| Packaging and deployment | Docker and hosted deployment planned |

## Getting started

### 1. Clone the repository and install dependencies

Prerequisites: Git, Python 3.12 or later, uv and access to the original Dunnhumby Complete Journey dataset.

```bash
git clone https://github.com/antznette1/dunnhumby-retail-intelligence.git
cd dunnhumby-retail-intelligence
uv sync --locked
```

### 2. Prepare the source data

Obtain the original Dunnhumby Complete Journey files from the dataset provider under its applicable terms. Source data and the generated warehouse are not distributed by this repository.

Extract the eight CSV files into the following directory:

```text
data/
  raw/
    campaign_desc.csv
    campaign_table.csv
    causal_data.csv
    coupon.csv
    coupon_redempt.csv
    hh_demographic.csv
    product.csv
    transaction_data.csv
```

The ingestion script validates exact record counts against the historical snapshot. Other versions or samples of the dataset will not necessarily satisfy these checks.

### 3. Build and validate the warehouse

Run from the repository root:

```bash
uv run python -m src.init_db
uv run python -m src.ingest
uv run python -m src.build_staging
uv run python -m src.build_models
```

The pipeline produces a persistent DuckDB database at `data/warehouse/retail.duckdb`. The staging and model builds validate expected record counts, control totals and analytical integrity before committing changes.

To inspect validation results separately:

```bash
uv run python -m src.run_sql sql/validate_staging.sql
uv run python -m src.run_sql sql/validate_models.sql
```

See [data engineering](learning/02_data_engineering/) and [data quality](learning/03_data_quality/) for the corresponding learning modules.

### 4. Configure a language model

The data engineering, statistical analysis and machine learning components do not require an LLM API key.

For natural-language investigations, create a local `.env` file in the repository root and configure a supported provider. Replace the placeholders with your own credentials and model ID.

**OpenAI**

```dotenv
LLM_PROVIDER=openai
OPENAI_API_KEY=your_api_key
OPENAI_MODEL=your_model_id
```

**Google Gemini**

```dotenv
LLM_PROVIDER=gemini
GOOGLE_API_KEY=your_api_key
GEMINI_MODEL=your_model_id
```

Choose a model that supports the tool calling and structured output required by the agent. Do not commit credentials to Git.

### 5. Launch RUDA

```bash
uv run streamlit run app.py
```

Open the local URL printed by Streamlit (normally `http://localhost:8501`).

You can also use the CLI to investigate a business question:

```bash
uv run python -m src.agent "What was the total retailer revenue across the dataset?" --provider openai
```

Replace `openai` with `gemini` to use your configured Gemini model.

## Testing and AI evaluation

The project evaluates the data pipeline, metric accuracy, analytical methods, scope handling, MCP integration, investigation planning, response validation, conversational behaviour and presentation logic.

### Run automated tests

```bash
uv run python -m pytest -q
```

Warehouse-dependent tests require the prepared database. Live model tests are skipped by default. Some tests exercise synthetic fixtures and can run without the original dataset.

### Evaluate the agent

```bash
uv run python -m tests.evaluate_agent --provider openai --suite commercial
```

Run an individual case:

```bash
uv run python -m tests.evaluate_agent --provider openai --case EVAL_018
```

The evaluation records numerical accuracy, required tools and arguments, execution failures, presentation checks, response validation, token usage and latency. Reports are saved under `tests/results/`.

A saved report can also be assessed using an LLM judge:

```bash
uv run python -m tests.evaluate_agent --judge path/to/report.json --judge-provider openai
```

Live agent evaluations and LLM judging may incur API charges.

### Evaluation results

During development, five realistic commercial requests were used to test planning, analytical completeness and efficiency.

| Commercial evaluation | Latest deterministic result |
|---|---|
| EVAL_014 — Week 92 trading review | Pass |
| EVAL_015 — Department dependency and performance comparison | Pass |
| EVAL_016 — Customer value and purchasing behaviour | Pass |
| EVAL_017 — Revenue diagnostics and promotion attribution | Pass |
| EVAL_018 — Commercial briefing | Pass |

Across the passing runs, the five cases used two model calls each and 30,386 total tokens, compared with 57,816 tokens in an earlier commercial evaluation (approximately 47% fewer tokens).

These are recorded OpenAI development results from 25 December 2026: four cases passed in a full run, and the remaining case passed on a focused rerun following a validator fix. They are not a fresh full-suite result after that fix, an independent semantic assessment or a controlled latency/cost benchmark. Gemini is supported, but equivalent evaluation results have not yet been established.

## Governance and reliability

The project demonstrates practical safeguards for conversational analytics:

- Registered business metrics and supported analytical scopes.
- Parameterised analytical queries and read-only warehouse access instead of unrestricted model-generated SQL.
- Validation of investigation plans, tool arguments and structured evidence.
- Evidence-linked presentation construction and response checks.
- Bounded model context, execution limits and error reporting.
- Explicit business definitions and limitations, including unsupported questions.

These controls improve reliability but do not guarantee that every natural-language interpretation or response is correct. Production security, access control, monitoring and broader adversarial evaluation remain separate work.

## Repository structure

```text
learning/     Learning modules and exercises
src/          Ingestion, analytics, semantic engine, MCP and agent code
sql/          Data transformations and validation queries
semantic/     Metric definitions, relationships and business rules
notebooks/    Exploratory analysis and customer segmentation
tests/        Automated tests and AI evaluation
config/       Historical dataset baseline and configuration
docs/         Technical and analytical documentation
archive/      Profiling, early infrastructure and development experiments
data/         Local source data and generated warehouse (not tracked)
app.py        RUDA Streamlit application
pyproject.toml
uv.lock
```

### Supporting documentation

- [Data dictionary](docs/data_dictionary.md)
- [Data model](docs/data_model.md)
- [Data quality register](docs/data_quality_register.md)
- [Transformation rules](docs/transformation_rules.md)
- [Testing strategy](docs/testing_strategy.md)
- [Analytical quality review](docs/analytical_quality_review.md)
- [Metric catalogue](semantic/metrics.yaml)
- [Business rules](semantic/business_rules.yaml)

## Dataset limitations

- The dataset describes historical purchasing behaviour within an observed household population.
- Weeks 1 and 102 are partially observed. Weeks 1–18 include household ramp-up; the comparable historical window is weeks 19–101.
- Customer-segmentation results refer to eligible households within the documented segmentation window, not necessarily all 2,500 observed households.
- Retailer revenue, customer expenditure and profit are different concepts. Profitability cannot be calculated without suitable cost data.
- Historical customer segments do not establish confirmed churn, future customer lifetime value or campaign responsiveness.
- Promotion exposure, statistical anomalies and mathematical revenue contributions do not establish causal promotional impact.

## Project status and next steps

RUDA is a working local conversational retail analytics application. The core warehouse, analytical methods, semantic layer, MCP integration, agent, presentations and evaluation framework are implemented.

The next phase focuses on hardening and reproducibility:

- Re-run the complete evaluation suite following the latest validation changes.
- Package the application with a simple, reproducible Docker setup.
- Introduce analytical result caching where profiling demonstrates a benefit.
- Extend evaluation, security controls and deployment monitoring.
- Expand the learning material and add predictive analytics as a separate module.

The goal is to make existing capabilities reliable before expanding the system further.

## Contributing

Contributions, alternative implementations and constructive feedback are welcome. Learners are encouraged to run the tests, challenge analytical assumptions and explore other approaches.

## Author

**Anthonette Adanyin**  
Lead Data Scientist

Building and documenting practical data and AI systems.
