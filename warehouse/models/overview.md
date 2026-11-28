{% docs __overview__ %}
# Procurement Intelligence Platform: analytics warehouse

This is the dbt + DuckDB warehouse behind the
[Procurement Intelligence Platform](https://github.com/marianunez-data/procurement-intelligence-platform), a portfolio project on the
procure-to-pay process of **Quayline Offshore Logistics**, a fictional port and energy-services company. All names and figures are
fictional, produced by a documented simulator.

It turns raw SAP-style extracts (requisitions, RFQs, purchase orders, approvals, goods receipts, payments, work orders) into one trusted
model of the purchasing pipeline. The forecasting notebooks, the Streamlit dashboard and the AI agent all read from it.

## Layers

| Layer | Schema | What it does |
|---|---|---|
| Sources | `sap_raw` | The 14 raw CSV extracts, read as text exactly as exported, defects included |
| Staging | `staging` | One model per source: types, names, de-duplication and data-quality flags |
| Intermediate | `intermediate` | Business logic: receipts, approvals and payments per line, the requisition lifecycle and the process event log |
| Marts | `marts` | Star schema for analysis: `fct_requisition_line` at the centre, dimensions, weekly backlog and forecasting tables, the ML feature store |
| KPIs | `kpis` | `kpi_monthly_company`: 22 governed KPIs with targets and status, driven by the `kpi_catalog` seed |

## Where to start

* **`fct_requisition_line`**: one row per requisition line with every stage date, duration, status, value and quality flag.
* **`fct_backlog_weekly`**: weekly stock and flow of the backlog by section and supplier origin.
* **`kpi_monthly_company`**: the KPI layer used by the executive cockpit.
* Click the round button at the bottom right to open the **lineage graph** from the raw extracts to the KPIs.

## Quality

42 data tests run on every build in CI: keys, relationships, accepted values, and custom checks such as the stock-and-flow identity of
the backlog (open lines this week equal last week plus created minus received minus cancelled) and the order of the process dates.
Every repaired record keeps a `dq_` flag, so any number can be traced back to the corrected source rows.

## Links

* Live dashboard: [procurement-intelligence-p2p.streamlit.app](https://procurement-intelligence-p2p.streamlit.app)
* Code, notebooks and README: [github.com/marianunez-data/procurement-intelligence-platform](https://github.com/marianunez-data/procurement-intelligence-platform)
{% enddocs %}
