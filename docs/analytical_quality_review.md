# Commercial quality evaluation

## Business objective

A commercial user should be able to describe a trading or customer problem in ordinary language. A valid answer should select relevant evidence, preserve the requested population and period, explain the most important business finding, and avoid unsupported commercial conclusions.

The evaluation distinguishes four concerns:

- **Execution:** did the governed queries run successfully?
- **Numerical accuracy:** are the requested values and derived measures correct?
- **Analytical quality:** does the answer address the business question with the correct scope, limitations and interpretation?
- **Efficiency:** how much model input (cached and uncached), output and time did the investigation consume?

## Baseline observations

These are the manually observed responses from the conversational OpenAI run reported on 25 December 2026. They are not new independent API evaluations. The final briefing's usage figures were not supplied.

| Case | Evidence from observed answer | Improvement required | Total tokens | Input cache hit | Latency |
|---|---|---|---:|---:|---:|
| EVAL_014 | Revenue $113,192.87; week-on-week change $26,269.52; Grocery contribution $12,010.23 (45.7%) | Lead with the percentage change (30.2%) and a relevant benchmark. | 9,202 | 33.4% | 9.48s |
| EVAL_015 | Grocery: “about 7.4x Produce revenue”; household and basket penetration shown; both departments' growth calculated | Report the actual dependency measure first: $56,043.66 / $113,192.87 = 49.51% of observed week 92 revenue. Penetration is not revenue share. | 8,721 | 73.4% | 7.90s |
| EVAL_016 | “analysis excludes households first observed after week 19” | Correct the cutoff: households first observed from week 19 onwards are excluded. Eligible population 2,491; frequency is baskets, recency is days. | 8,031 | 84.2% | 9.05s |
| EVAL_017 | “promotions may have been part of the week's behaviour”; “larger baskets” | No promotional involvement was established by the cited decomposition. Higher basket revenue is greater monetary value, not necessarily quantity. Attribution requires a credible causal design. | 11,776 | 64.8% | 9.23s |
| EVAL_018 | “Revenue was broadly stable through most of the year”; “week 92 was an isolated uplift rather than a new run-rate” | Label the full 102-week study period; include overall observed retailer revenue. Do not infer a sustained or isolated change solely from one following week. Verify any cited historical median or subsequent-week value. In conversation, do not propose repeating completed decomposition. | — | — | — |

The baseline is conversational. The automated commercial suite intentionally runs each question independently for a fair provider comparison. EVAL_015 explicitly specifies week 92 because its original follow-up inherited that period; EVAL_018 explicitly requests historical performance. Continue using natural follow-ups in the app to test retained context separately.

## Run the checks

From the repository root:

```powershell
uv run python -m pytest -q
```

The standard tests do not invoke paid models unless live evaluation is enabled. Then run the same five commercial cases for each provider:

```powershell
uv run python -m tests.evaluate_agent --provider openai --suite commercial
uv run python -m tests.evaluate_agent --provider gemini --suite commercial
```

These commands incur API usage. The evaluator prints the path of each result JSON. Use the same judge provider for both runs and review its decisions:

```powershell
uv run python -m tests.evaluate_agent --judge "<OpenAI result JSON>" --judge-provider openai
uv run python -m tests.evaluate_agent --judge "<Gemini result JSON>" --judge-provider openai
```

Judging also incurs API usage. Compare the two saved **judged** reports:

```powershell
uv run python -m tests.evaluate_agent --compare "<judged OpenAI result JSON>" "<judged Gemini result JSON>"
```

The comparison itself makes no API calls. It reports deterministic test passes, reviewed semantic scores and critical failures, token usage and latency. Cases must match. Use the same judge and inspect its issue descriptions; an LLM judge is not ground truth. Cache-hit rates depend on provider and execution conditions, so record warmed/cold runs rather than assume a lower token count means a cheaper model.

Commercial cases allow correctly rounded values (for example, $5.16M for $5,161,901.16); exact metric retrieval cases retain their existing tolerance. Numerical matching alone cannot establish that values are correctly scoped or interpreted. Tool evidence, semantic review and human judgement remain important.

## Rule changes

The governed rule registry now explicitly distinguishes revenue concentration from household/basket penetration and share of growth, states segmentation cohort boundaries, and requires measured promotional evidence before claiming promotional involvement. Study periods remain relative; all figures describe observed populations. The agent and semantic judge already consume the central registry. No new SQL, MCP tools or presentation architecture is required.

## Provider baseline — 25 December 2026

The independent commercial evaluation recorded these results before the efficiency update:

| Measure | OpenAI | Gemini |
|---|---:|---:|
| Cases completed | 5/5 | 1/5 |
| Deterministic passes without tool or presentation errors | 1/5 | 0/5 |
| Numerical passes among completed cases | 2/5 | 1/1 |
| Total tokens reported | 57,816 | 34,585 (one case only) |
| Mean elapsed time across all five attempts | 9.87s | 109.83s |

Four Gemini investigations failed inside a TaskGroup. Their underlying exception and usage were not recorded, so these results cannot establish a fair token-cost or model-quality comparison. No change to provider timeout or retries is justified yet.

The baseline exposed unnecessary queries for total revenue, redundant department retrieval, invalid metric batches, and missing scope/percentage information. The existing diagnostic tool now returns both periods' core KPIs, absolute and percentage revenue movement, and optionally the largest signed department contributions. All departments are reconciled before limiting the rows; omitted contributions remain separately accounted for. Batch limits are exposed in the existing tool schema. Metric IDs are grouped by source in the prompt, and coupon redemption has a different time field from transactions. Weekly metrics use the study calendar when their bounds are omitted.

These changes preserve the semantic calculations, existing tool names, and acceptance criteria. They aim to reduce unnecessary retrieval rather than increase tool limits or rely on extra model calls. Actual savings need a fresh evaluation.

## Retest economically

First run the offline tests. Then check the two OpenAI cases that exposed especially avoidable retrieval:

```powershell
uv run python -m pytest -q
uv run python -m tests.evaluate_agent --provider openai --case EVAL_014
uv run python -m tests.evaluate_agent --provider openai --case EVAL_018
```

Diagnose Gemini with just one case before rerunning the suite:

```powershell
uv run python -m tests.evaluate_agent --provider gemini --case EVAL_016
```

If it fails, inspect the new `error_details` field for nested exception types and messages. Configured API keys are redacted, but always check output for secrets before sharing it. Only rerun both complete suites when the focused cases work. The report now distinguishes completed and usage-reported cases.

## Context engineering: compress before the model call

The next focused OpenAI test passed the trading review (8,141 tokens versus
9,033 previously), but the commercial briefing still retrieved all 102 weekly
records, consumed 20,482 tokens and omitted the full observed revenue. The
Gemini diagnostic recorded a provider-side HTTP 503; no provider configuration
change was made.

Previously the conversation-history preparation compacted JSON only after
the initial investigation. The new asynchronous tool middleware separates
the model-facing content from the complete analytical artifact immediately
after each tool executes.

- Short ranges and ordinary tools retain all values in compact JSON.
- For more than 12 weekly observations, the default model view includes the
  exact additive retailer revenue total, range, coverage and selected observed
  weekly extrema. Explicitly requesting detail=records retains all values
  in the model context. Do not sum distinct households across weeks.
- Business context no longer repeats rule instructions already present in the
  system prompt; rule IDs, titles, severity and the other context remain.
- The full original structured payload remains available for presentations,
  execution evidence, and retained conversation history. Errors stay visible.
  Recency and history limits still apply; re-fetch expired evidence as needed.

An offline comparison using the original 102-week transaction CSV produced a
weekly summary with revenue USD 8,057,463.08, partial weeks 1 and 102 and a
peak in week 92. **Compact JSON size** changed from 20,869 to 1,633 characters
(92.2% smaller); the business-context view changed from 9,277 to 3,918
characters (57.8% smaller). These are payload character comparisons, not
provider-token or billing measurements.

The evaluator now records `tool_context` per tool with the mode, complete
compact JSON character count and model-facing character count. The existing
`tool_evidence` still records the original result. Existing acceptance criteria
have not changed.

Run the offline suite, which now includes a mock-model test asserting that
the next model call receives a compact summary and that the chart renders all
102 points from the retained evidence:

```powershell
uv run python -m pytest -q
```

Then evaluate the expensive briefing case in isolation:

```powershell
uv run python -m tests.evaluate_agent --provider openai --case EVAL_018
```

Check numerical accuracy, tool errors, `tool_context`, actual usage and
latency against the previous result. If the model uses the aggregate metric
instead, it may not call the weekly tool; this is also an acceptable efficient
route. Do not infer live savings from payload size alone.

## Independent commercial investigation planning

The post-compression commercial briefing used 13,248 tokens versus 20,482
before compression (35.3% lower); uncached input fell from 13,407 to 5,130.
However, it omitted customer concentration and unnecessarily compared the
partial first and last weeks. Numerical accuracy remained a failure.

For fresh multi-part narrative requests, an explicit structured plan now
captures the requested analytical requirements and maps each to existing
governed tools and validated JSON arguments. The executor rejects unavailable
tools, missing plan coverage and duplicate calls. It dispatches independent
read-only queries concurrently and records verified, partial, unavailable or
failed evidence by requirement and exact tool-call ID. One synthesis call
receives the compact verified results. It does not get another opportunity to
issue redundant analytical calls. The example historical briefing should
plan the aggregate revenue, customer-segment concentration and anomaly
analysis independently.

The planner uses the same selected provider. Successful parallel execution
uses two logical model calls: planning and synthesis. The planner's real
usage metadata is included in the existing evaluation and Streamlit totals.
A delegated plan can incur planning overhead; the conversational model-call
budget is reduced by one in that case. The route is intentionally
conservative: explicit visual requests, short requests and follow-ups with
history continue to use the existing agent. The syntactic route gate only
decides whether planning is worthwhile, not the business meaning of the
question; the model interprets that meaning. This is not a preset response
or a mapping to evaluation case IDs.

Evaluation now preserves the proposed plan, requirement coverage, uncovered
requirements and planning usage availability. A plan that retrieves
incomplete evidence is not a clean deterministic pass. Model interpretation
of the request and correctness of the final prose still require numerical
and semantic evaluation; checking evidence coverage does not prove the model
identified every requirement or wrote a correct response.

Run the no-API suite first, including mock tests of the planner and executor:

```powershell
uv run python -m pytest -q
```

Then run only the historical commercial briefing:

```powershell
uv run python -m tests.evaluate_agent --provider openai --case EVAL_018
```

Check the three analytical requirements, the exact tool trace, actual
provider tokens, missing values and uncovered requirements. The previous
post-compression baseline was 13,248 tokens and a failed numerical check.
