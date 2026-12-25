# Module 10 - Building the AI Analyst

The commercial director wants to investigate retail performance without manually selecting metrics, writing SQL or requesting separate analyses from the data team.

Our analytical capabilities are already available through MCP. We now need an application that can interpret business questions, select appropriate analytical tools and communicate the results.

## 1. What should the AI analyst do?

Consider the following business question:

"What contributed to the revenue increase in study week 92?"

Answering this question may require several analytical operations:

1. Establish whether the revenue increase is unusual.
2. Identify the relevant comparison period.
3. Quantify the contributions of different revenue drivers.
4. Investigate department-level contributions.
5. Explain the findings and relevant limitations.

The AI agent coordinates these operations using our existing analytical tools.

The underlying calculations remain the responsibility of the semantic engine, statistical functions and DuckDB.

## 2. Why use an agent?

A conventional analytical application follows predefined execution paths.

An agent can select different analytical tools depending on the business question and the results returned by previous tools.

For example, a request for total revenue requires a simple metric calculation, while a revenue investigation may require several analytical operations.

We use an agent because the analytical workflow varies according to the question.

For predictable, fixed business processes, a predefined workflow may be simpler, cheaper and more reliable.

## 3. How we built the agent

We use LangChain, LangGraph and the MCP adapters to connect a language model to our analytical tools.

| Component | Responsibility |
|---|---|
| LangChain | Agent construction and model integration |
| LangGraph | Agent execution and state management |
| MCP adapters | Connecting the agent to MCP tools |
| Language model | Question interpretation and tool selection |
| MCP server | Access to existing analytical capabilities |
| Semantic engine and analytical functions | Business calculations |

Implementation:

- [Agent](../../src/agent.py)
- [Language model configuration](../../src/llm.py)
- [MCP server](../../src/mcp_server.py)

```mermaid id="agentarchitecture"
flowchart TD
    A[Business question] --> B[AI agent]
    C[Business rules and metric context] --> B
    B --> D[MCP client]
    D <--> E[MCP server]
    E --> F[Analytical functions]
    F --> G[DuckDB]
    G --> F
    F --> E
    E --> D
    D --> B
    B --> H[Business answer]
```

The agent can request additional analytical results when necessary before producing its final response.

## 4. Providing business context

The language model needs to understand the business definitions and limitations established in the earlier modules.

Our agent constructs its system instructions using the registered metrics and business rules.

This includes guidance on:

- Selecting governed metrics.
- Using appropriate analytical periods.
- Distinguishing retailer revenue from customer expenditure.
- Avoiding unsupported causal conclusions.
- Communicating data limitations.
- Using sufficient evidence without unnecessary tool calls.

These instructions guide the model's behaviour, but they do not guarantee compliance.

We evaluate that behaviour separately in Module 11.

## 5. Configuring the language model

The implementation supports OpenAI and Google Gemini through a common model configuration function.

Create a local `.env` file containing the credentials and model identifiers for your selected provider.

```dotenv id="agentenv"
LLM_PROVIDER=openai

OPENAI_API_KEY=your_api_key
OPENAI_MODEL=your_model_id

GOOGLE_API_KEY=your_api_key
GEMINI_MODEL=your_model_id
```

Only the credentials and model configuration for the selected provider are required when running the agent.

Never publish the `.env` file or commit API credentials to the repository.

Implementation: [llm.py](../../src/llm.py)

The provider abstraction allows us to compare different language models without rewriting the analytical tools.

API usage may incur costs.

## 6. Running a business investigation

Install the project dependencies if required:

```bash id="agentdependencies"
uv sync
```

### Retrieve a business metric

```bash id="agentmetric"
uv run python -m src.agent "What was the total retailer revenue across the dataset?" --provider openai
```

Expected revenue: $8,057,463.08.

The agent should select the registered retailer revenue metric and retrieve its value through MCP.

### Investigate unusual revenue performance

```bash id="agentdiagnostics"
uv run python -m src.agent "What contributed to the revenue increase in study week 92?" --provider openai
```

The relevant analytical evidence includes:

| Finding | Value |
|---|---:|
| Week 92 revenue | $113,192.87 |
| Revenue increase from week 91 | $26,269.52 |
| Average basket revenue contribution | $12,689.38 |
| Shopping frequency contribution | $7,401.01 |
| Active household contribution | $6,179.13 |
| Grocery contribution | $12,010.23 |

The agent should explain the mathematical contributions without presenting them as proven causal effects.

### Investigate customer segments

```bash id="agentsegments"
uv run python -m src.agent "Which customer segment contributes the most revenue?" --provider openai
```

The expected result identifies high-value frequent shoppers, representing approximately 36.73% of eligible households and 71.49% of their revenue.

The agent retrieves aggregated segment profiles rather than individual household records.

## 7. What happens when a question cannot be answered?

A commercial director may ask:

"What is our profit margin?"

The available dataset does not contain product costs.

```bash id="agentunsupported"
uv run python -m src.agent "What is our profit margin?" --provider openai
```

The expected behaviour is to explain why the requested measure cannot be calculated.

The agent should not invent cost information or substitute retailer revenue for profit.

Recognising unsupported requests is part of analytical reliability.

## 8. Controlling execution and cost

An agent may request several analytical tools while investigating a question.

Repeated or unnecessary tool calls increase execution time and model usage costs.

Our implementation includes execution limits:

| Control | Configured limit |
|---|---:|
| Model calls | 6 |
| Tool calls | 8 |
| Graph recursion | 50 |

The agent is also instructed to avoid repeating successful tool calls and to stop investigating when sufficient evidence is available.

These controls limit execution but do not independently guarantee a correct or complete final answer.

The limits should be reviewed against actual business investigations and evaluation results.

## 9. What other tools could we use?

| Framework or approach | Potential application |
|---|---|
| OpenAI Agents SDK | Agent development using OpenAI models and tools |
| Google ADK | Agent development and orchestration |
| Microsoft Agent Framework | Enterprise agent workflows and orchestration |
| Pydantic AI | Typed agent development and structured outputs |
| CrewAI | Role-based and multi-agent workflows |
| Direct model tool calling | Simpler applications without an additional agent framework |

We use LangChain and LangGraph because they provide model integration, tool calling and agent execution controls that suit our current architecture.

A single agent is sufficient for the initial analytical requirements. Additional agents would introduce coordination and evaluation complexity without an established business need.

## 10. Observing agent behaviour

The command-line implementation displays tool calls and their execution status.

This allows us to inspect which analytical tools were selected, which arguments were supplied and whether execution succeeded.

A plausible final answer is not sufficient evidence that the agent used the correct analytical method.

We therefore need to evaluate both the answer and the underlying tool execution.

## Next

We have connected the language model to our analytical capabilities.

The next step is to establish whether the agent consistently produces accurate, grounded and commercially appropriate answers.

[Module 11 - AI Evaluation](../11_ai_evaluation/README.md)

[Return to the project roadmap](../../README.md)
