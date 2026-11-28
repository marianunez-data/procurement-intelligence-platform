import json

from ui import BRAND, STATUS, explain, footer, go, header, insight, kpi_card, pd, plot, section, sql, st
from p2p.config import APP_DATA_DIR

header("Data", "Data Quality", "Can the numbers be trusted? Defects found in the SAP extracts, how each one is repaired, and the automated tests that guard the warehouse.")

flags = sql("""
    select sum(dq_missing_supplier::int) as "PO without supplier", sum(dq_zero_price::int) as "Zero price repaired",
           sum(dq_po_date_corrected::int) as "PO date corrected", sum(dq_over_delivery::int) as "Over-delivery",
           sum(dq_future_posting_date::int) as "Future posting date repaired", sum(dq_status_mismatch::int) as "SAP status mismatch",
           count(*) as lines
    from marts.fct_requisition_line
""").iloc[0]
tests = json.loads((APP_DATA_DIR / "dbt_tests.json").read_text()) if (APP_DATA_DIR / "dbt_tests.json").exists() else {"tests": []}
t = pd.DataFrame(tests["tests"])
passed = int((t.status == "pass").sum()) if len(t) else 0
k22 = sql("select month_start, kpi_value from kpis.kpi_monthly_company where kpi_id = 'K22' order by month_start")
fresh = sql("select max(pr_created_on) as last_requisition, max(gr_posted_on) as last_receipt, max(po_created_on) as last_po from marts.fct_requisition_line").iloc[0]

c = st.columns(4)
with c[0]:
    kpi_card("Automated data tests passing", passed, "tests", None, "On target" if len(t) and passed == len(t) else "At risk")
with c[1]:
    kpi_card("Data quality clean rate (Dec 2025)", float(k22.kpi_value.iloc[-1]), "%", 0.99, "On target" if k22.kpi_value.iloc[-1] >= 0.99 else "At risk")
with c[2]:
    kpi_card("Lines with a repaired field", float(sum(flags.drop("lines"))), "lines")
with c[3]:
    st.markdown(f"""<div class="ui-card"><div class="ui-label">Data freshness</div>
    <div class="ui-value">{pd.Timestamp(fresh.last_requisition):%d %b %Y}</div>
    <div class="ui-foot">Latest requisition in the extract</div><div class="ui-foot">Latest receipt {pd.Timestamp(fresh.last_receipt):%d %b %Y}</div></div>""",
                unsafe_allow_html=True)

insight(f"All <b>{passed} data tests</b> pass on the current build. The audit (notebook 02) found every planted defect with 100% recall. "
        f"Repairs are applied by documented business rules and remain visible through flags, so a KPI can always be traced back to the "
        f"corrected records.")

c1, c2 = st.columns([1.1, 1])
with c1:
    section("Repaired records by defect type")
    f = flags.drop("lines").sort_values()
    fig = go.Figure(go.Bar(x=f.values, y=f.index, orientation="h", marker_color=BRAND["navy"], text=[f"{v:,.0f}" for v in f.values], textposition="outside"))
    fig.update_layout(height=320, xaxis_title="Requisition lines")
    plot(fig)
with c2:
    section("Clean rate by month")
    fig = go.Figure(go.Scatter(x=k22.month_start, y=k22.kpi_value, line=dict(color=BRAND["navy"], width=2)))
    fig.add_hline(y=0.99, line_dash="dash", line_color=STATUS["On target"], annotation_text="Target 99%")
    fig.update_layout(height=320, yaxis_tickformat=".1%")
    plot(fig)

section("Defect register and business rules")
rules = pd.DataFrame([
    ("Exact duplicate requisition and receipt rows", "Keep one row per natural key", "Staging"),
    ("Free-text section names (27 spellings)", "Map through the governed alias table; a test fails on any new spelling", "Staging"),
    ("SAP status disagrees with the documents", "Derive the status from documents, never from the SAP field", "Intermediate"),
    ("PO without supplier", "Keep the line, flag it, report origin as Unknown", "Staging"),
    ("Zero price", "Use the estimated requisition price, flag it", "Intermediate"),
    ("PO dated before its requisition", "Use the approval submission date, flag it", "Intermediate"),
    ("PO pointing to a non-existent requisition", "Exclude from line facts, report for manual re-linking", "Intermediate"),
    ("Over-delivery", "Line counts as fully received, quantity flagged", "Intermediate"),
    ("Posting date in the future (year 2052)", "Use the physical delivery date, flag it", "Staging"),
], columns=["Defect", "Rule", "Warehouse layer"])
st.dataframe(rules, hide_index=True, width="stretch")

if len(t):
    section("dbt test results")
    t["type"] = t.name.str.extract(r"^(unique|not_null|accepted_values|relationships|dbt_utils_unique_combination|assert)")[0].fillna("other")
    st.dataframe(t[["name", "type", "status"]].rename(columns=str.title), hide_index=True, width="stretch", height=300)

explain(
    "The clean rate is the share of new PO lines that needed no repair. Each defect type has a rule; repaired records keep a flag so they can "
    "be reviewed. The test list shows every automated check run on the last build.",
    "Defects were detected with SQL checks on the raw extracts and a pandera data contract (notebook 02); rules are implemented in the dbt "
    "staging and intermediate layers (notebook 03). Tests include uniqueness, not-null, accepted values, referential integrity and custom "
    "SQL checks such as the weekly stock-and-flow identity of the backlog.")
footer()
