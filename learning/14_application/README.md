# Module 14 - Building the Retail Intelligence Application

The commercial team needs an accessible interface for exploring retail performance, understanding customer segments and conducting AI-powered investigations.

Until now, our analytical capabilities have been available through notebooks, Python functions and command-line tools.

We bring these capabilities together in an interactive application using Streamlit.

## 1. What should business users be able to do?

The application is organised around three commercial requirements.

| Application page | Business requirement |
|---|---|
| Overview | Understand overall retail performance |
| Customer Intelligence | Explore household purchasing segments |
| AI Analyst | Investigate business questions using natural language |

The interface consumes the analytical capabilities developed in earlier modules rather than implementing separate business calculations.

## 2. Retail performance overview

The overview provides a summary of historical retail performance.

| Metric | Historical value |
|---|---:|
| Retailer revenue | $8,057,463.08 |
| Active households | 2,500 |
| Shopping baskets | 276,484 |
| Average basket revenue | $29.14 |

Users can explore weekly revenue performance and identify unusual periods.

The visualisation also distinguishes the initial household participation ramp-up from the comparable historical period.

This helps users interpret revenue trends without treating every observed week as directly comparable.

The page uses the existing semantic engine and revenue diagnostics functions.

## 3. Customer intelligence

The marketing team can explore the customer segments developed in Module 07.

The page presents:

- Household and revenue shares by segment.
- Purchasing characteristics.
- Segment-level revenue contributions.
- The eligible household population.

The analysis covers 2,491 eligible households and five customer groups, including households without observed purchases.

The segmentation describes historical purchasing behaviour. It does not predict confirmed customer churn or establish which marketing intervention would be effective.

## 4. AI-powered investigations

The AI Analyst page allows business users to submit natural-language questions.

Example questions include:

- What was total retailer revenue?
- What contributed to the revenue increase in week 92?
- Which customer segment generates the most revenue?
- What is the retailer's profit margin?

The application sends the question to the existing AI agent, which selects analytical tools through MCP.

The final response is displayed alongside supporting execution information, including tool evidence, token usage and investigation latency.

Users can also download the investigation response as a Markdown report.

The current implementation handles individual investigations. Persistent multi-turn conversations are planned in Module 13.

## 5. How we built the application

We use Streamlit for the user interface and Plotly for interactive visualisations.

Implementation: [app.py](../../app.py)

```mermaid id="applicationarchitecture"
flowchart TD
    A[Streamlit application] --> B[Overview]
    A --> C[Customer Intelligence]
    A --> D[AI Analyst]
    B --> E[Semantic engine]
    B --> F[Revenue diagnostics]
    C --> G[Customer segmentation]
    D --> H[AI agent]
    H --> I[MCP server]
    I --> E
    I --> F
    I --> G
    E --> J[DuckDB]
    F --> J
    G --> J
```

| Component | Responsibility |
|---|---|
| Streamlit | Application interface and interaction |
| Plotly | Interactive analytical visualisations |
| Semantic engine | Governed metric calculations |
| Revenue diagnostics | Statistical investigations |
| Customer segmentation | Household purchasing profiles |
| AI agent and MCP | Natural-language analytical investigations |
| DuckDB | Analytical data storage and execution |

The application reuses existing analytical functions.

This ensures that business metrics remain consistent between the command-line implementation, analytical tools and application interface.

## 6. Running the application

Ensure the warehouse has been built using the instructions in [Module 02](../02_data_engineering/README.md).

Install the project dependencies:

```bash id="appinstall"
uv sync
```

Configure the language model credentials in the local .env file if you intend to use the AI Analyst page.

Start the application:

```bash id="appstart"
uv run streamlit run app.py
```

Open the local address displayed in the terminal, normally:

http://localhost:8501

The Overview and Customer Intelligence pages do not require language model API calls.

The AI Analyst page requires a configured language model provider and may incur API usage costs.

## 7. What other application frameworks could we use?

| Tool | Potential application |
|---|---|
| Streamlit | Rapid development of Python analytical applications |
| Gradio | Interactive machine learning and AI demonstrations |
| Plotly Dash | Custom analytical dashboards and applications |
| R Shiny | Interactive statistical and analytical applications |
| FastAPI with React | Separately developed backend services and frontend interfaces |
| Power BI | Governed business intelligence reporting and visualisation |

We use Streamlit because the project is primarily Python-based and requires a relatively lightweight interface for analytics and AI investigations.

A larger commercial application may require a separate frontend, backend services, authentication and more advanced application state management.

## 8. Current application limitations

The current implementation is a local prototype.

| Capability | Status |
|---|---|
| Retail performance overview | Implemented |
| Customer segmentation visualisation | Implemented |
| Natural-language investigations | Implemented |
| Analytical tool evidence | Implemented |
| Provider selection | Implemented |
| Investigation report download | Implemented; end-to-end verification pending |
| Persistent multi-turn conversations | Planned |
| User authentication and authorisation | Not implemented |
| Public deployment | Planned |
| Application-level cost controls | Not implemented |

These limitations must be addressed according to the intended deployment environment and business requirements.

## Next

The application brings our analytical and AI capabilities together in a single interface.

The next stage is to prepare the application for deployment, including environment configuration, dependency management, security and operational considerations.

[Module 15 - Deployment](../15_deployment/README.md)

[Return to the project roadmap](../../README.md)
