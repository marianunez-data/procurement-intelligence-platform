from ui import footer, header, st

header("About", "About this project", "What this dashboard is, how it was built and where to find the code and the analysis.")

st.markdown("""
#### The case
**Quayline Offshore Logistics** is a fictional port and energy-services base with four business units (Port Operations, Fleet and
Workshop, Power Generation, Marine Services). About half of its spare parts are imported, so long and uncertain lead times put equipment
availability at risk. This application gives procurement, maintenance, finance and management one trusted view of the pipeline, forecasts
with honest uncertainty, arrival dates for every open order and a simulator to test decisions before taking them.

All names, suppliers and figures are **fictional**, produced by a documented simulator that reproduces how a real procure-to-pay process
behaves, including planted data-quality defects and five business shocks.

#### How it is built
| Layer | Technology | What it does |
|---|---|---|
| Data generation | Python, NumPy | Four years of SAP-like extracts with known ground truth |
| Warehouse | dbt, DuckDB, SQL | Staging, star schema, governed KPI layer, feature store, 42 data tests |
| Data science | statsforecast, LightGBM, XGBoost, neuralforecast, Chronos, lifelines, SHAP | 17 forecasting approaches, Monte Carlo simulation, survival analysis |
| Product | Streamlit, Plotly | This dashboard |
| AI | Tool-calling agent, MCP server, evaluation suite | Natural-language access with guardrails |
| Engineering | pytest, GitHub Actions, Docker | Tests, CI and reproducible deployment |

#### Where to go next
* **Notebooks 00 to 13**: the full laboratory with storytelling, from data generation to conclusions.
* **README**: architecture, results and how to run everything locally (links below).
* **Executive KPI Cockpit**: start here for the business view.
""")
REPO = "https://github.com/marianunez-data/procurement-intelligence-platform"
st.markdown(f"""
#### Author and links
Portfolio project by **María Camila González Núñez**.

* Source code and README: [{REPO.removeprefix("https://")}]({REPO})
* Notebooks: [notebooks folder]({REPO}/tree/main/notebooks)
* Warehouse documentation (dbt): [marianunez-data.github.io/procurement-intelligence-platform](https://marianunez-data.github.io/procurement-intelligence-platform)
* LinkedIn: [marianunez-data](https://www.linkedin.com/in/marianunez-data)
""")
footer()
