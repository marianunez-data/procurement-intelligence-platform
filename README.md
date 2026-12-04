# Procurement Intelligence Platform

**Forecasting, simulation and an AI agent for the procure-to-pay process of an offshore logistics company.**

When spare parts arrive late, cranes, tugboats and generators stop. This project gives a (fictional) port and energy-services company
one trusted view of its purchasing pipeline. It forecasts demand, backlog and cash with honest uncertainty, predicts when every open
order will arrive, and simulates management decisions before they are taken. Managers can also ask questions in plain language.

[![CI](https://github.com/marianunez-data/procurement-intelligence-platform/actions/workflows/ci.yml/badge.svg)](https://github.com/marianunez-data/procurement-intelligence-platform/actions)
![Python](https://img.shields.io/badge/python-3.12-0d366b) ![dbt](https://img.shields.io/badge/dbt-DuckDB-0d366b) ![License](https://img.shields.io/badge/license-MIT-0d366b)

**Live dashboard:** [procurement-intelligence-p2p.streamlit.app](https://procurement-intelligence-p2p.streamlit.app)  |  **dbt docs:** [marianunez-data.github.io/procurement-intelligence-platform](https://marianunez-data.github.io/procurement-intelligence-platform)

![Executive KPI Cockpit](docs/images/cockpit.png)

> All company names, suppliers, people and figures are fictional, produced by a documented simulator (notebook 01). No real company data is used.

---

## Results at a glance

| Question | Approach | Result on the unseen year 2025 |
|---|---|---|
| How many requisitions will each section raise in the next 12 weeks? | Arena of **17 approaches**: baselines, ETS, Theta, SARIMAX, Croston, TSB, Prophet, LightGBM, XGBoost, Random Forest, N-HiTS, N-BEATS, Chronos (zero-shot), ensemble, **structural Monte Carlo** | Monte Carlo best (MASE **0.875**, 80% intervals cover **80%**); gradient boosting and ensemble statistically tied; seasonal naive 1.22 |
| How much cash goes out each week? | Process Monte Carlo against statistical models | Monte Carlo best: MASE **0.70** vs 0.76 for ETS, 13% WAPE |
| How big will the backlog be? | Same arena | A simple **Theta** model wins (3.5% WAPE): the right answer is not always the complex one |
| When will this PO arrive? | Survival analysis with censored open orders (log-normal AFT) | **20% less error** than the usual shortcut, which promised dates **11.6 days too early**; **95.5%** of lines arrived by the P90 date; ageing-risk AUC **0.92** (validated against what really happened after the extraction date) |
| What if we change policies, sourcing or capacity? | Stage-by-stage process simulation | +20% demand adds about **275** open lines in 12 weeks; +10 points of local sourcing removes about **135** |
| Which model should the company use? | Diebold-Mariano tests and a **weighted decision scorecard** (accuracy, uncertainty, robustness, explainability, cost, maintainability) | Seven **model selection cards**, one per business decision |
| Can the data be trusted? | dbt warehouse, data contracts, SQL audit | **100% recall** on all planted defects; **33 models, 42 data tests**; KPI engine contract-tested against dbt |

---

## What is inside

```mermaid
flowchart LR
    A[Simulator<br/>SAP-like extracts<br/>with known ground truth] --> B[dbt + DuckDB<br/>staging, star schema,<br/>KPI layer, feature store]
    B --> C[Notebooks 00-13<br/>EDA, 17 forecasting approaches,<br/>Monte Carlo, survival, SHAP]
    C --> D[Artifacts<br/>forecasts, ETAs,<br/>scorecard]
    B --> E[Streamlit dashboard<br/>11 pages]
    D --> E
    B --> F[AI agent<br/>13 tools, guardrails, RAG]
    D --> F
    F --> G[MCP server]
    F --> E
    H[GitHub Actions<br/>tests, dbt build, agent evals] -.-> B
```

| Folder | Content |
|---|---|
| [`notebooks/`](notebooks) | The laboratory, step by step with storytelling: context, data generation, audit, warehouse, SQL lab, EDA, features and split, statistical, ML (with SHAP), deep learning and foundation models, Monte Carlo, model arena, survival analysis, conclusions |
| [`warehouse/`](warehouse) | dbt project: sources, staging, intermediate, marts (star schema), KPI layer, feature store, generic and custom tests |
| [`src/p2p/`](src/p2p) | Python package: generator, forecasting models and backtest engine, Monte Carlo, survival, KPI engine, agent, theme |
| [`app/`](app) | Streamlit dashboard: KPI cockpit, backlog, suppliers, spend and cash, forecast arena, scenario planner, lead-time predictor, SQL explorer, data quality, agent |
| [`mcp_server/`](mcp_server) | The agent's tools exposed through the Model Context Protocol |
| [`evals/`](evals) | Evaluation suite for the agent (tool choice, grounding, guardrails) |
| [`docs/`](docs) | Architecture, deployment guide, model card, case study, the policy documents the agent searches |
| [`tests/`](tests) | 73 tests: metrics, guardrails, generator, warehouse identities, leakage, KPI contract, simulator, agent routing, every app page |

## The notebooks

| # | Notebook | Highlights |
|---|---|---|
| 00 | [Business context](notebooks/00_business_context.ipynb) | Stakeholders, business questions, success metrics |
| 01 | [Data generation](notebooks/01_data_generation.ipynb) | Four-layer simulator, demand drivers, five shocks, planted defects |
| 02 | [Ingestion and audit](notebooks/02_data_ingestion_and_audit.ipynb) | Bronze layer, pandera contract, six quality dimensions, 100% recall |
| 03 | [Warehouse (dbt)](notebooks/03_cleaning_and_warehouse.ipynb) | Cleaning rules as code, star schema, tests, governed KPIs |
| 04 | [SQL Analytics Lab](notebooks/04_sql_analytics_lab.ipynb) | Window functions, gaps and islands, ASOF join, cohorts, Pareto, process mining, SCD type 2 |
| 05 | [Exploratory analysis](notebooks/05_exploratory_analysis.ipynb) | STL, stationarity, intermittency, over-dispersion, leading indicators |
| 06 | [Features and split](notebooks/06_features_and_split.ipynb) | Rolling-origin design, SQL feature store, empirical leakage audit |
| 07 | [Statistical models](notebooks/07_statistical_models.ipynb) | Baselines, ETS, Theta, SARIMAX with the maintenance plan, Croston, TSB, Prophet |
| 08 | [Machine learning and SHAP](notebooks/08_machine_learning_models.ipynb) | Global direct multi-horizon models, conformal intervals, SHAP |
| 09 | [Deep learning and foundation models](notebooks/09_deep_learning_and_foundation_models.ipynb) | N-HiTS, N-BEATS, Chronos zero-shot, the interval-collapse lesson |
| 10 | [Monte Carlo](notebooks/10_monte_carlo_simulation.ipynb) | Structural demand and process simulators, calibration, six management scenarios |
| 11 | [Model arena](notebooks/11_model_arena_and_selection.ipynb) | Final leaderboard, Diebold-Mariano, robustness, hierarchy (MinT), scorecard, selection cards |
| 12 | [Survival analysis](notebooks/12_survival_lead_time.ipynb) | Kaplan-Meier, Cox, AFT, time ratios, validation against the future, ageing risk |
| 13 | [KPIs, impact and conclusions](notebooks/13_kpis_impact_and_conclusions.ipynb) | KPI tree, business impact, recommendations, limitations, roadmap |

## The dashboard

| | |
|---|---|
| ![Backlog](docs/images/backlog.png) | ![Forecast arena](docs/images/forecast_arena.png) |
| ![Scenario planner](docs/images/scenario_planner.png) | ![Agent](docs/images/agent.png) |

Every page has an insight headline for executives, a "How to read this" panel for non-technical users and a "Methodology" panel for
technical readers. Filters apply across the KPIs, and tables can be exported.

## The AI agent

* **13 read-only tools:** governed KPIs, KPI change breakdown, SQL on the warehouse, demand forecast, backlog and cash forecast, SHAP
  explanation, model recommendation, arrival dates, at-risk lines, Monte Carlo scenarios, policy search (RAG), email drafts.
* **Guardrails:** SQL validation (single SELECT, analytical schemas only, no file access, row cap), scope control, prompt-injection and
  destructive-request refusal. It never sends messages.
* **Traceable:** every answer shows the tools, arguments, timings and SQL behind it.
* **Model-agnostic:** any OpenAI-compatible provider (Groq and Gemini have free tiers). Without a key it runs in a transparent offline mode
  that calls the same tools, so the demo never breaks.
* **MCP server:** `python mcp_server/server.py` makes the same tools available to Claude Desktop or any MCP client.
* **Evaluations:** 30 cases in CI (tool selection, grounded numbers, policy content, guardrails). The offline router passes all of them; run
  `make evals` with an API key to score a live model.

## Run it locally

```bash
git clone https://github.com/marianunez-data/procurement-intelligence-platform.git
cd procurement-intelligence-platform
python -m venv .venv && source .venv/bin/activate

# Dashboard only (uses the prebuilt artifacts in data/app)
pip install -r requirements.txt && pip install -e .
streamlit run app/streamlit_app.py

# Full laboratory
pip install -r requirements-dev.txt && pip install -e .
make data warehouse      # 10 s + 5 s
make test
make experiments         # about 30 minutes, cached in reports/experiments
make notebooks artifacts evals
```

`make help` lists every step. Deployment to Streamlit Community Cloud, GitHub Pages and Hugging Face Spaces (all free, no credit card)
is described in [docs/deployment.md](docs/deployment.md).

## Tech stack

Python 3.12, DuckDB, dbt, SQL, pandas, statsforecast, hierarchicalforecast, LightGBM, XGBoost, scikit-learn, Prophet, neuralforecast
(PyTorch), Chronos, lifelines, SHAP, pandera, Plotly, Matplotlib, Streamlit, OpenAI-compatible LLM APIs, Model Context Protocol, pytest,
GitHub Actions, Docker.

## Honest limitations

The data is simulated, and the structural Monte Carlo mirrors how it was generated, so its lead would probably shrink on real data. One
test year ranks models but cannot separate the top group with certainty. Material-level inventory decisions are out of scope. See
notebook 13 for the full list and the improvement roadmap.

## Author

**María Camila González Núñez**. Data Scientist, Analytics Engineer and AI Engineer.
LinkedIn: [marianunez-data](https://www.linkedin.com/in/marianunez-data)  |  GitHub: [marianunez-data](https://github.com/marianunez-data)

Licensed under the MIT License.

---

**Maria Camila Gonzalez Nuñez** · [GitHub](https://github.com/marianunez-data) · [LinkedIn](https://www.linkedin.com/in/marianunez-data) · [Portfolio](https://marianunez-data.github.io)
