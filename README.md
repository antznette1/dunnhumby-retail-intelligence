# From Data to AI

## Dunnhumby Retail Intelligence

A hands-on, end-to-end project exploring how traditional data analytics,
machine learning and AI engineering can work together to solve real
business problems.

Using the Dunnhumby Complete Journey retail dataset, we build a retail
intelligence system that allows business users to investigate commercial
performance through natural-language questions, governed analytical tools
and machine learning.

## Who is this project for?

- Data analysts looking to develop their AI skills.
- Data scientists interested in building AI-powered applications.
- Data engineers exploring data foundations for AI.
- AI engineers interested in tool calling, evaluation and reliable AI systems.
- Anyone looking for a practical, end-to-end data and AI project.

## Choose your learning module

You can follow the entire project or select individual modules based on
your learning objectives.

| Module | Topic | Status |
|---|---|---|
| [01](learning/01_business_requirements/) | Business requirements and project scoping | Planned |
| [02](learning/02_data_engineering/) | Data ingestion and engineering | Implemented |
| [03](learning/03_data_quality/) | Data quality and testing | Implemented |
| [04](learning/04_exploratory_analysis/) | Exploratory data analysis | Implemented |
| [05](learning/05_semantic_layer/) | Semantic layers and governed metrics | Implemented |
| [06](learning/06_statistical_analysis/) | Statistical and diagnostic analytics | Implemented |
| [07](learning/07_machine_learning/) | Machine learning and customer segmentation | Implemented |
| [08](learning/08_predictive_analytics/) | Predictive analytics | Planned |
| [09](learning/09_mcp/) | Model Context Protocol (MCP) | Implemented |
| [10](learning/10_ai_agents/) | AI agents and tool calling | Implemented |
| [11](learning/11_ai_evaluation/) | AI evaluation and LLM-as-a-judge | Implemented |
| [12](learning/12_ai_security/) | AI security and guardrails | In progress |
| [13](learning/13_conversational_ai/) | Conversational AI and memory | Planned |
| [14](learning/14_application/) | AI application development | Prototype |
| [15](learning/15_deployment/) | Deployment and monitoring | Planned |

Implementation status refers to the underlying technical capability.
Learning documentation is being released progressively.

## Choose your learning path

| Learning path | Recommended modules |
|---|---|
| Data Analyst | 01, 02, 03, 04, 05, 06 |
| Data Engineer | 02, 03, 05 |
| Data Scientist | 04, 06, 07, 08 |
| AI Engineer | 05, 09, 10, 11, 12, 13 |
| End-to-end AI Developer | All modules |

Each module will provide its own prerequisites, implementation guide,
exercises and validation instructions.

## Technology stack

| Area | Technology |
|---|---|
| Database | DuckDB |
| Data transformation | SQL, Python |
| Data analysis | Pandas, NumPy |
| Visualisation | Plotly |
| Machine learning | Scikit-learn |
| Semantic layer | YAML, Python |
| AI orchestration | LangChain, LangGraph |
| Tool integration | MCP |
| Language models | OpenAI, Google Gemini |
| Evaluation | Pytest, LLM-as-a-judge |
| Application | Streamlit |
| Dependency management | uv |
| Deployment | Hugging Face Spaces (planned) |

## System architecture

```mermaid
flowchart TD
    A[Retail source data] --> B[Raw data]
    B --> C[Staging]
    C --> D[Analytical data models]
    D --> E[Semantic layer]
    E --> F[Analytical tools]
    D --> G[Machine learning]
    G --> F
    F --> H[MCP server]
    H --> I[AI agent]
    I --> J[Retail intelligence application]
    E --> J
    G --> J
    I --> K[AI evaluation]
```

## Repository structure

```text
learning/     Learning modules and exercises
src/          Reusable Python implementation
sql/          SQL transformations and validation
semantic/     Metric definitions and business rules
notebooks/    Exploratory analysis and experiments
tests/        Automated tests and AI evaluation
config/       Project configuration
docs/         Technical documentation
data/         Local datasets and analytical database
archive/      Earlier development experiments
app.py        Streamlit application
```

## Getting started

### Prerequisites

- Python 3.12
- uv package manager
- Git
- Access to the Dunnhumby Complete Journey dataset

An OpenAI or Google Gemini API key is required only for modules that
execute language models.

### Install dependencies

```bash
uv sync
```

### Prepare the data

Data acquisition and database setup instructions will be provided in
Module 02.

### Run the application

Once the analytical database and required configuration are available:

```bash
uv run streamlit run app.py
```

### Run the AI agent

```bash
uv run python -m src.agent "What was the total retailer revenue across the dataset?" --provider openai
```

## Project principles

- Start with a business problem.
- Validate data before building models.
- Define business metrics explicitly.
- Use deterministic analytical tools where appropriate.
- Evaluate AI outputs against actual evidence.
- Distinguish statistical relationships from causal conclusions.
- Document limitations and technical decisions.
- Keep analytical logic reusable and testable.

## Dataset limitations

This project uses historical household purchasing data.

The dataset does not establish confirmed customer churn, true customer
lifetime value, product profitability or causal promotional impact.

All monetary measures must be interpreted using their documented
business definitions.

## Project status

This is an evolving learning project. New capabilities, implementation
guides, experiments and lessons will be added progressively.

## Contributing

Contributions, alternative implementations and constructive feedback
are welcome.

Learners are encouraged to experiment with the code, challenge the
analytical assumptions and explore alternative approaches.

## Author

Anthonette Adanyin

Lead Data Scientist

Building and documenting practical data and AI systems.