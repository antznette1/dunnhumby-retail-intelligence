# RUDA consolidated reliability update

This is an overlay of the supplied source repository. Keep your existing
warehouse, raw data, notebooks, documentation, environment and credentials.
No dependency or lockfile changes were made.

## Installation

Stop Streamlit. From the existing project directory, extract the archive over
the current source files (keep the original source ZIP as a backup). Run:

```powershell
uv run python -m pytest -q
```

The default suite does not use LLM APIs. Historical warehouse integration
tests run when `data/warehouse/retail.duckdb` exists. Paid semantic-judge tests
require the explicit `--live` option.

If the tests pass, start:

```powershell
uv run streamlit run app.py
```

Start a new conversation after replacing the source. Old browser sessions may
contain messages and presentation state from the previous response contract.

## Acceptance conversation

1. Click **Retail performance**. This known action should show the four cards
   with **zero model calls and zero LLM tokens**.
2. Ask “What is the same analysis for Grocery only?” The expected historical
   values are $4,093,814.14, 2,500 households, 215,411 baskets, and $19.00
   selected product-line revenue per qualifying basket.
3. Ask “Show the same KPIs for Grocery in week 92.”
4. Ask “Compare these KPIs with week 91.” The expected deltas are +27.28%,
   +6.91%, +18.09%, and +7.78%.
5. Ask “Plot retailer revenue from weeks 89 to 92.” Confirm the chart and short
   analytical summary, not a duplicated list of chart points.
6. Ask “Calculate profit margin by department.” RUDA must explain that costs
   are unavailable, not substitute revenue for profit.

Enable Developer mode for actual per-turn model/tool calls, token usage, input
cache statistics, evidence, and reproducible parameterised SQL. The natural
language KPI path is designed for one model call and one MCP tool call when
the model selects the standalone `show_kpis` tool.

## What changed

- Case-insensitive text-category matching at the governed SQL layer; ambiguous
  conflicting scopes are rejected and unknown category labels are reported.
  The MCP boundary also routes unambiguous product fields mistakenly supplied
  in filters into the segment dictionary.
- Compatible metric expressions are grouped by shared source, approved joins,
  and scope into one fact-table aggregate per scope. Product-category
  validation is a separate dimension lookup. Pre-aggregations and contextual
  ratios retain independent plans. No metric formula has been duplicated.
- MCP discovery and execution share a single session per investigation.
- The known overview button bypasses the LLM. Standalone KPI requests use one
  direct tool, eliminating the separate presentation and structured response
  steps. Charts and investigations still use analytical tools and the model.
- Only compact metric evidence is sent to the model. Full SQL remains
  reconstructible in the semantic layer; developer mode shows the compiled plan.
- Conversation history is bounded at two complete turns and approximately
  2,000 tokens. If an oversized result is dropped, the previous intent is
  retained as context and the agent must retrieve evidence again if needed.
- Comparative cards derive percentage changes and insight headlines from
  verified values. A category basket metric describes selected product-line
  revenue per qualifying basket, not full basket spend.
- A Streamlit rerun retains the ongoing future instead of submitting another
  API request. An investigation has a two-minute overall wait timeout.
- The semantic-engine test file previously contained diagnostics code, not
  tests. It now includes a small DuckDB fixture, actual historical regression
  cases, a batch/grain check, case variants, unknown categories, and safe
  scope checks. Conversation tests cover presentation calculations, bounded
  context, actual LangChain graph routing with scripted models, and a UI smoke
  test. The evaluator reads displayed values and only counts current-turn
  tool executions. It recognises equivalent governed batch calls.

## Verification status

The original CSV ZIP was independently processed to establish these baselines:

| Scope | Retailer revenue | Active households | Baskets | Mean selected revenue per basket |
|---|---:|---:|---:|---:|
| Full dataset | 8,057,463.08 | 2,500 | 276,484 | 29.1426016695 |
| Grocery | 4,093,814.14 | 2,500 | 215,411 | 19.0046661498 |
| Grocery week 92 | 56,043.66 | 1,331 | 2,677 | 20.9352484124 |
| Grocery week 91 | 44,033.43 | 1,245 | 2,267 | 19.4236568152 |

Python syntax compilation and independent fixture SQL checks passed. The
original mixed-case Grocery failure was reproduced with compiled SQL; the
revised aggregate checks passed for the four case variants. The actual revised
batch SQL also returned all four expected baseline groups above on all
2,595,732 original transaction records using a temporary SQLite stand-in.
This checks the query arithmetic and casing on real records, but is not a
DuckDB integration test. The presentation
logic was tested with framework test doubles: all four comparison deltas,
the deterministic title, scope matching, nested errors, and incompatible
chart series validation passed.

**Important limitation:** The workspace did not have the locked DuckDB,
LangChain, Plotly, Streamlit and pytest packages. Dependency downloads were
blocked/timed out. The full pytest suite, real MCP adapter/LangChain graph,
Streamlit runtime, DuckDB engine and real provider benchmarks therefore still
need to be executed in your existing Windows environment. No paid model
requests were made here. Lower token usage for free-text requests is an
architectural expectation, not a measured provider result.

The system prompt decreased from about 8.7k to 6.5k characters. The exact
provider token counts and latency must be benchmarked locally. Prompt-cache hit
rate is not an analytical-result cache and does not reduce total input tokens.

Persistent analytical caching and arbitrary dimension-based grouped
queries are intentionally deferred until this regression suite passes.
