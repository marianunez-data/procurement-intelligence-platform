# Case study: Procurement Intelligence Platform

*Text ready for a portfolio page. Replace the placeholders with your links.*

## The problem
A port and energy-services company depends on imported spare parts. A foreign order takes about four months from request to receipt, one
in three critical parts arrives late, and nobody can say when a specific order will arrive. Every department sees only its own step of the
purchasing pipeline, and management decisions (approval rules, sourcing mix, finance service levels) are taken without knowing their effect.

## What I built
* **A realistic dataset with known answers.** A simulator that produces four years of SAP-like extracts, with demand drivers, five
  business shocks and planted data-quality defects, so every model can be checked against the truth.
* **A tested analytics warehouse.** dbt and DuckDB: cleaning rules as code, a star schema, 22 governed KPIs with owners and targets, a
  leakage-audited feature store, and 42 automated data tests.
* **A forecasting arena.** Seventeen approaches, from naive benchmarks to gradient boosting, neural networks, a pretrained foundation model
  and two Monte Carlo simulators, compared on an unseen year with significance tests and a decision scorecard.
* **Arrival dates that respect open orders.** Survival analysis, validated against what actually happened after the extraction date.
* **A decision simulator.** What happens to backlog and cash if approvals are faster, demand grows or sourcing moves local.
* **A product and an assistant.** A professional Streamlit dashboard and a tool-calling AI agent with guardrails, an MCP server and an
  evaluation suite.

## Results
* The structural simulation was the most accurate and best-calibrated demand forecast (MASE 0.875; 80% intervals contain 80% of actuals).
* Cash-out forecast error of 13%, better than every statistical model.
* Arrival-date error reduced by a fifth, and a systematic 11.6-day optimism removed.
* An ageing-risk score that ranks late orders with AUC 0.92.
* Scenario results that put a number on each management option before spending money.

## What I learned
Model choice is a business decision: several models were statistically tied, and calibration, robustness, cost and explainability decided.
The simplest model won for the backlog, and understanding the mechanism (simulation) beat black-box accuracy for demand and cash.

**Links:** dashboard [procurement-intelligence-platform.streamlit.app](https://procurement-intelligence-platform.streamlit.app) | code [github.com/marianunez-data/procurement-intelligence-platform](https://github.com/marianunez-data/procurement-intelligence-platform) | notebooks [notebooks](https://github.com/marianunez-data/procurement-intelligence-platform/tree/main/notebooks)
