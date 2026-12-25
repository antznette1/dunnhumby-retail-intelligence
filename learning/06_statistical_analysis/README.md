# Module 06 — Statistical Analysis

The commercial director notices a significant increase in weekly revenue and wants to understand whether this represents unusual performance and what contributed to the increase.

A dashboard can show that revenue increased. We need analytical methods that help the business investigate the change systematically.

In this module, we build three capabilities:

- Revenue anomaly detection.
- Revenue driver decomposition.
- Department-level revenue contribution analysis.

Implementation: [revenue_diagnostics.py](../../src/revenue_diagnostics.py)

## 1. What should we consider normal performance?

In Module 04, we identified an initial household participation ramp-up and partially observed study weeks.

For this project, we use weeks 19–101 as the historical comparison period.

| Measure | Value |
|---|---:|
| Comparable weeks | 83 |
| Median weekly revenue | $86,810.11 |
| Median absolute deviation | $3,716.29 |

This baseline assumes that the selected weeks provide a sufficiently comparable representation of historical purchasing activity.

If the retailer experienced a structural change, significant expansion or changing seasonal patterns, a different baseline might be necessary.

## 2. Is the revenue increase unusual?

The commercial team needs a consistent way to identify periods that warrant further investigation.

We use the modified Z-score, which measures how far an observation is from the median relative to the median absolute deviation (MAD).

Modified Z-score:

```text id="modifiedz"
0.67449 × (observed value - median) / MAD
```

We select an absolute modified Z-score threshold of 3.5.

The median and MAD are less sensitive to extreme observations than the mean and standard deviation, making them useful for identifying unusual values in our historical revenue series.

The threshold is an analytical choice rather than a universal business rule. A lower threshold would identify more potential anomalies, while a higher threshold would restrict investigations to more extreme observations.

Run the existing implementation:

```bash id="detectanomalies"
uv run python -c "from src.revenue_diagnostics import detect_revenue_anomalies; print(detect_revenue_anomalies())"
```

### Result

| Measure | Value |
|---|---:|
| Anomalous study week | 92 |
| Weekly revenue | $113,192.87 |
| Modified Z-score | 4.79 |
| Detection threshold | 3.5 |

Week 92 exceeds our selected threshold and becomes a candidate for further investigation.

An anomaly does not establish a data error, fraud or successful marketing activity. It identifies an observation that is unusual relative to the selected baseline.

## 3. What contributed to the revenue increase?

The commercial director wants to understand whether the increase came from more households shopping, more frequent shopping or higher revenue per basket.

We express retailer revenue as:

```text id="revenuedrivers"
Revenue = Active households
          × Baskets per household
          × Average basket revenue
```

Compare week 92 with the preceding complete study week.

| Metric | Week 91 | Week 92 |
|---|---:|---:|
| Retailer revenue | $86,923.35 | $113,192.87 |
| Active households | 1,342 | 1,428 |
| Total baskets | 2,933 | 3,362 |
| Baskets per household | 2.19 | 2.35 |
| Average basket revenue | $29.64 | $33.67 |

Revenue increased by $26,269.52, approximately 30.22%.

All three revenue drivers increased, but comparing their percentage changes does not directly establish how much each contributed to the total revenue difference.

## 4. Decomposing the revenue change

We use Logarithmic Mean Divisia Index (LMDI) decomposition to quantify the mathematical contribution of each revenue driver.

LMDI is appropriate for our multiplicative revenue identity because it allocates the observed change across the factors without leaving a material unexplained residual.

For positive revenue and driver values, the contribution of each factor is calculated using the logarithmic mean of the two revenue values and the logarithmic change in that factor.

The implementation handles equal revenue values separately and validates the inputs before calculating contributions.

Run:

```bash id="decomposerevenue"
uv run python -c "from src.revenue_diagnostics import decompose_revenue_change; print(decompose_revenue_change(91, 92))"
```

### Result

| Revenue driver | Contribution | Share of change |
|---|---:|---:|
| Active households | $6,179.13 | 23.52% |
| Shopping frequency | $7,401.01 | 28.17% |
| Average basket revenue | $12,689.38 | 48.30% |
| Total revenue change | $26,269.52 | Approximately 100% |

Average basket revenue made the largest mathematical contribution to the observed increase.

This does not establish why average basket revenue increased. Changes in product mix, prices, promotions or purchasing behaviour may require further investigation.

LMDI provides an accounting decomposition of the revenue change, not a causal explanation.

## 5. Which departments contributed to the increase?

The category managers want to understand where the additional revenue was generated.

We calculate the revenue difference for each department between weeks 91 and 92.

Run:

```bash id="departmentcontributions"
uv run python -c "from src.revenue_diagnostics import analyse_department_contributions; print(analyse_department_contributions(91, 92))"
```

### Leading department contributions

| Department | Revenue contribution |
|---|---:|
| Grocery | $12,010.23 |
| Drug GM | $3,273.85 |
| Produce | $2,317.32 |
| Meat | $2,097.08 |
| Misc Sales Tran | $1,674.71 |

Grocery accounts for approximately 45.72% of the total revenue increase.

The complete department-level contributions, including any negative changes, reconcile to the overall revenue difference.

This gives the commercial team a starting point for more detailed category investigations.

Department contributions and LMDI driver contributions are two different breakdowns of the same revenue change. They must not be added together.

## 6. How we built the analytical capabilities

We use Python, SQL, DuckDB and the metric definitions established in the semantic layer.

| Component | Responsibility |
|---|---|
| Semantic registry | Consistent business metric definitions |
| DuckDB | Weekly and department-level aggregation |
| Python | Statistical calculations and decomposition |
| revenue_diagnostics.py | Reusable analytical functions |

The production implementation contains four main analytical functions:

| Function | Purpose |
|---|---|
| get_weekly_metrics | Retrieve weekly revenue and purchasing metrics |
| detect_revenue_anomalies | Identify unusual historical revenue periods |
| decompose_revenue_change | Quantify revenue driver contributions |
| analyse_department_contributions | Quantify department-level revenue changes |

Explore the [implementation](../../src/revenue_diagnostics.py).

These functions can be executed independently of an AI model. Later, they will become analytical tools that our AI agent can select when investigating revenue performance.

## 7. What other analytical methods could we use?

The selected methods reflect the historical dataset and the business questions being investigated.

| Method | Potential application |
|---|---|
| Standard Z-score | Identifying unusual observations in stable distributions |
| Interquartile range | Distribution-based outlier detection |
| STL decomposition | Investigating trend, seasonality and unusual residuals |
| Isolation Forest | Detecting unusual observations across multiple features |
| Control charts | Monitoring ongoing operational performance |
| Shapley decomposition | Allocating changes across interacting factors |
| Regression analysis | Investigating statistical relationships between variables |

Libraries such as SciPy, statsmodels and scikit-learn provide implementations of many statistical and machine learning methods.

We use modified Z-scores and LMDI because they are relatively transparent, interpretable and aligned with our current commercial investigation requirements.

More complex methods may be appropriate when the business needs to account for seasonality, multiple interacting signals or changing performance baselines.

## 8. Testing the analytical methods

```bash id="diagnostictests"
uv run pytest tests/test_revenue_diagnostics.py -q
```

The validation requirements include:

- Valid study periods and anomaly thresholds.
- Appropriate handling of incomplete comparison weeks.
- Positive inputs for logarithmic decomposition.
- Reconciliation of revenue driver contributions.
- Reconciliation of department-level contributions.

The mathematical results must reconcile before they are presented to business users or consumed by an AI agent.

Passing these checks establishes numerical consistency, not causal validity.

## Next

We have established methods for investigating revenue performance.

The next business requirement is to understand how purchasing behaviour differs across households and identify commercially meaningful customer groups.

[Module 07 — Machine Learning](../07_machine_learning/)

[Return to the project roadmap](../../README.md)
