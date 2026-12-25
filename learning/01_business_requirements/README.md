# Module 01 — Business Requirements and Project Scoping

## The business brief

A retail organisation wants to improve how its commercial and marketing teams access and use data.

The organisation collects information about customer purchases, products, campaigns and coupon redemptions. However, answering business questions often requires manual analysis and repeated requests to the data team.

The objective is to build an analytical application that allows business users to investigate retail performance and customer behaviour using natural language.

We will use the Dunnhumby Complete Journey dataset to develop this solution.

## 1. Understanding the business requirements

Different stakeholders have different information needs.

| Stakeholder | Business questions |
|---|---|
| Commercial director | How is revenue performing? What contributes to changes in performance? |
| Marketing team | How are households responding to campaigns? |
| Category managers | Which products and departments contribute most to revenue? |
| Customer insight team | Which households generate the most revenue? Which may become inactive? |
| Data team | How can we provide reliable, consistent and reusable analytical results? |

These requirements determine the capabilities we need to build.

## 2. Translating requirements into analytical capabilities

A stakeholder asking why revenue increased may need more than a comparison between two revenue figures.

We may need to investigate whether the change is unusual, whether more households purchased, whether shopping frequency changed or whether revenue per basket increased.

| Business requirement | Analytical capability |
|---|---|
| Understand retail performance | Descriptive analytics and business metrics |
| Investigate revenue changes | Anomaly detection and revenue decomposition |
| Understand customer behaviour | Customer segmentation |
| Identify potential purchasing inactivity | Predictive modelling |
| Understand campaign activity | Participation and redemption analysis |
| Enable independent business investigations | AI-powered analytical application |

## 3. Can the available data support these requirements?

Before committing to a business requirement, we need to establish whether the necessary information is available.

The dataset contains transaction records, product information, household demographics, campaign participation, coupon eligibility, redemption events and promotion configurations.

See the [data dictionary](../../docs/data_dictionary.md) for the available fields.

| Business requirement | Initial feasibility assessment |
|---|---|
| Calculate retailer revenue | Supported by transaction data |
| Investigate revenue changes | Supported through descriptive and diagnostic analysis |
| Segment households | Supported by historical purchasing behaviour |
| Predict purchasing inactivity | Subject to target definition and model evaluation |
| Analyse campaign participation and redemptions | Supported, subject to observation coverage |
| Calculate profitability | Unsupported without cost information |
| Establish confirmed customer churn | Unsupported without additional customer status information |
| Calculate campaign ROI | Unsupported without campaign costs and attributable returns |
| Establish causal promotional impact | Requires an appropriate causal inference design |

Where the original requirement cannot be supported, we agree an alternative that the available data can reasonably address.

For example, instead of promising to identify customers who have churned, we will investigate future observed purchasing inactivity.

These are initial scoping decisions. The source data investigations in Module 02 will help confirm or refine them.

## 4. Why an AI-powered application?

Business investigations often involve follow-up questions that were not anticipated when a dashboard was designed.

A commercial manager might ask:

> How did revenue perform in the latest complete study week?

Followed by:

> What contributed to the change in revenue?

And then:

> Which departments contributed most to that change?

We want users to investigate these questions without manually writing SQL or requesting a separate analysis from the data team.

The language model will interpret questions, select analytical tools and communicate findings. SQL and Python will perform the underlying calculations.

A semantic layer will establish consistent business definitions and approved analytical relationships.

## 5. Project scope

We will develop the solution in stages.

| Stage | Purpose |
|---|---|
| Data preparation and validation | Establish a reliable analytical foundation |
| Exploratory analysis | Understand retail performance and purchasing behaviour |
| Semantic layer | Define consistent business metrics |
| Statistical analysis | Investigate unusual performance and revenue changes |
| Machine learning | Identify customer purchasing segments |
| Predictive analytics | Investigate future purchasing inactivity |
| MCP and AI agents | Connect business questions to analytical tools |
| AI evaluation and security | Assess accuracy, reliability and safe tool usage |
| Application and deployment | Make the analytical capabilities accessible |

The application will support commercial decision-making. It will not independently execute commercial decisions.

## 6. How will we measure success?

| Requirement | Acceptance criterion |
|---|---|
| Data integrity | Required validation checks pass |
| Financial accuracy | Revenue reconciles across analytical layers |
| Metric consistency | Calculations follow agreed business definitions |
| Diagnostic accuracy | Revenue contributions reconcile to observed changes |
| Customer segmentation | Every eligible household receives one segment |
| Predictive performance | Models are evaluated against appropriate baselines |
| AI accuracy | Numerical answers match reference analytical results |
| AI reliability | Material claims are supported by analytical evidence |
| Scope awareness | Unsupported questions are identified and explained |
| Security | Analytical tools cannot modify source data |

These criteria will guide implementation and testing throughout the project.

## Next

With the initial business requirements established, we can begin investigating the source data and determining how to prepare it for analysis.

[Module 02 — Data Ingestion and Engineering](../02_data_engineering/)

[Return to the project roadmap](../../README.md)
