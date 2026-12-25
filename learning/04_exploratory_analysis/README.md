# Module 04 - Exploratory Data Analysis

The commercial director wants to understand how the retailer is performing, what drives revenue and whether there are periods that require further investigation.

Before building statistical models or AI analytical tools, we explore the historical data to understand its distribution, patterns and limitations.

We use SQL to retrieve analytical data from DuckDB and Python to explore and visualise the results.

## 1. Getting started

Complete the warehouse setup in [Module 02](../02_data_engineering/) before starting this analysis.

Open the [sales performance notebook](../../notebooks/01_sales_performance.ipynb) in Jupyter or VS Code.

Select the project Python environment and execute the notebook cells in order.

The notebook contains the SQL queries, Python analysis and visualisations used throughout this module.

## 2. How is the retailer performing?

Start by establishing the overall scale of purchasing activity.

| Metric | Value |
|---|---:|
| Retailer revenue | $8,057,463.08 |
| Customer expenditure | $8,014,851.54 |
| Active households | 2,500 |
| Shopping baskets | 276,484 |
| Average basket revenue | $29.14 |
| Active stores | 582 |

These figures establish a historical performance baseline.

However, overall totals do not explain how performance changes over time or how purchasing behaviour varies across households and departments.

## 3. Are we comparing equivalent periods?

The commercial team wants to understand weekly revenue performance.

The weekly revenue analysis shows that household participation increases substantially during the early study weeks.

By week 18, 2,491 of the 2,500 households had made their first recorded purchase.

Including the early participation ramp-up in our normal performance baseline could make later revenue appear unusually high.

For this project, we select weeks 19–101 as the comparable historical period.

This gives us 83 complete study weeks and excludes the initial participation ramp-up and the partially observed final week.

This is an analytical decision based on the observed dataset. It does not mean that the earlier transactions are invalid or that week 19 is a universally appropriate starting point.

## 4. What does normal weekly performance look like?

Explore the weekly revenue distribution for the selected comparable period.

| Statistic | Weekly revenue |
|---|---:|
| Mean | $87,103.98 |
| Median | $86,810.11 |
| Standard deviation | $6,395.71 |
| Minimum | $72,536.88 |
| Maximum | $113,192.87 |

Week 92 stands out as a period of particularly high revenue.

At this stage, we identify it as a candidate for further investigation rather than immediately declaring it a statistical anomaly.

This observation informs the formal anomaly detection analysis in Module 06.

## 5. What contributes to weekly revenue?

Revenue can be expressed as:

Active households × Baskets per household × Average basket revenue

This relationship gives the commercial team three areas to investigate when revenue changes:

- The number of households purchasing.
- How frequently those households shop.
- The revenue generated per basket.

The notebook explores the relationship between weekly revenue and these measures.

Correlation helps identify patterns worth investigating, but it does not establish causation or independently quantify each factor's contribution.

We will use revenue decomposition in Module 06 to investigate these contributions more formally.

## 6. What does a typical shopping basket look like?

The commercial team wants to understand how much revenue a typical shopping basket generates.

| Statistic | Basket revenue |
|---|---:|
| Mean | $29.14 |
| Median | $17.07 |
| 95th percentile | $101.64 |
| 99th percentile | $174.12 |
| Maximum | $961.49 |

The basket revenue distribution is positively skewed, with a relatively small number of high-value baskets.

The highest-value 20% of baskets account for approximately 58.63% of total revenue.

If the business asks for the average basket revenue, the arithmetic mean is appropriate.

If the business wants to understand a typical basket, the median may provide a more representative measure for this distribution.

Both measures are useful, but they answer different questions.

This distinction will inform the metric definitions in our semantic layer.

## 7. Which departments contribute most to revenue?

The category managers want to understand the distribution of revenue across departments.

| Department | Revenue |
|---|---:|
| Grocery | $4,093,814.14 |
| Drug GM | $1,055,358.03 |
| Produce | $557,452.11 |
| Meat | $548,786.81 |
| Kiosk-Gas | $544,222.28 |
| Meat-Pckgd | $412,436.77 |

Grocery accounts for approximately 50.81% of retailer revenue.

This establishes its commercial importance and provides a starting point for investigating department-level contributions to revenue changes.

However, revenue contribution does not establish department profitability because product cost information is unavailable.

## 8. What does this mean for the next stage?

The exploratory analysis informs several decisions in the subsequent modules.

| Finding | Subsequent analytical decision |
|---|---|
| Early household participation ramp-up | Establish a comparable historical baseline |
| Unusually high revenue in week 92 | Investigate using formal anomaly detection |
| Multiple components of revenue | Quantify contributions using revenue decomposition |
| Skewed basket revenue distribution | Maintain separate mean and median metrics |
| Concentration of revenue across departments | Support department-level diagnostics |
| Variation in household purchasing behaviour | Investigate customer segmentation |

The purpose of exploratory analysis is to develop a better understanding of the business data and establish which analytical methods are appropriate.

The complete analysis is available in the [sales performance notebook](../../notebooks/01_sales_performance.ipynb).

## Next

Before connecting these analytical capabilities to an AI system, we need consistent definitions for the business metrics and relationships it will use.

[Module 05 - Semantic Layer](../05_semantic_layer/)

[Return to the project roadmap](../../README.md)
