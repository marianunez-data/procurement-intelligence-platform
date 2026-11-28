from ui import (BRAND, explain, footer, go, header, insight, kpi_card, kpis_for, pd, period_filter, plot, scope_filter, section, sql, st,
                STATUS, fmt)

header("Overview", "Executive KPI Cockpit", "Procurement performance against target, with the trend behind every number.")

start, end, pstart, pend, label = period_filter("cockpit")
flt = scope_filter("cockpit")
cur = kpis_for(start, end, flt).set_index("kpi_id")
prev = kpis_for(pstart, pend, flt).set_index("kpi_id")
cur["delta"] = cur.value.astype(float) - prev.value.astype(float)

counts = cur.status.value_counts()
off = cur[cur.status == "Off target"]
worst = off.kpi_name.tolist()[:3]
bl = cur.loc["K03"]
insight(f"<b>{label}:</b> {counts.get('On target', 0)} KPIs on target, {counts.get('At risk', 0)} at risk and "
        f"{counts.get('Off target', 0)} off target. Open backlog is {fmt(bl.value, 'lines')} lines "
        f"({'above' if bl.value > bl.target else 'within'} the target of {fmt(bl.target, 'lines')}). "
        + (f"Weakest areas: {', '.join(worst)}." if worst else "No KPI is off target."))

section("North-star measures")
c1, c2, c3 = st.columns([1.2, 1.2, 1])
for col, k in [(c1, "K01"), (c2, "K02")]:
    with col:
        r = cur.loc[k]
        kpi_card(r.kpi_name, r.value, r.unit, r.target, r.status, r.delta, r.direction, hero=True)
with c3:
    fig = go.Figure(go.Bar(x=[counts.get(s, 0) for s in ["On target", "At risk", "Off target"]], y=["On target", "At risk", "Off target"],
                           orientation="h", marker_color=[STATUS[s] for s in ["On target", "At risk", "Off target"]],
                           text=[counts.get(s, 0) for s in ["On target", "At risk", "Off target"]], textposition="outside"))
    fig.update_layout(height=190, title="KPI status count", xaxis=dict(visible=False), yaxis=dict(autorange="reversed"), margin=dict(t=36, b=0))
    plot(fig)

areas = [("Backlog", ["K03", "K04", "K05", "K06", "K07"]), ("Cycle time and suppliers", ["K08", "K09", "K10", "K11", "K12", "K13", "K14"]),
         ("Process, finance and operations", ["K15", "K16", "K17", "K18", "K19", "K20", "K21", "K22"])]
for title, ids in areas:
    section(title)
    for i in range(0, len(ids), 4):
        cols = st.columns(4)
        for col, k in zip(cols, ids[i:i + 4]):
            with col:
                r = cur.loc[k]
                kpi_card(r.kpi_name, r.value, r.unit, r.target, r.status if r.status != "No data" else None, r.delta, r.direction)

section("Trend against target")
cat = cur.reset_index()[["kpi_id", "kpi_name", "unit", "target", "amber_threshold", "direction", "definition", "owner"]]
choice = st.selectbox("KPI", cat.kpi_id, format_func=lambda k: f"{k}  {cat.set_index('kpi_id').loc[k, 'kpi_name']}", index=10)
hist = sql("select month_start, kpi_value, target, amber_threshold from kpis.kpi_monthly_company where kpi_id = ? order by month_start", (choice,))
meta = cat.set_index("kpi_id").loc[choice]
fig = go.Figure()
fig.add_trace(go.Scatter(x=hist.month_start, y=hist.kpi_value, name="Company (monthly)", line=dict(color=BRAND["navy"], width=2.5)))
if pd.notna(meta.target):
    fig.add_hline(y=meta.target, line_dash="dash", line_color=STATUS["On target"], annotation_text="Target", annotation_position="top left")
    fig.add_hline(y=meta.amber_threshold, line_dash="dot", line_color=STATUS["At risk"], annotation_text="Risk threshold",
                  annotation_position="bottom left")
fig.update_layout(height=340, title=f"{meta.kpi_name}, monthly, company level", yaxis_tickformat=".0%" if meta.unit == "%" else ",")
plot(fig)
st.caption(f"Definition: {meta.definition}. Owner: {meta.owner}.")

explain(
    "Each card shows the value for the selected period and scope, the target, the change against the previous period and a status "
    "label. **On target** meets the target, **At risk** is between the target and the risk threshold, **Off target** is beyond it. "
    "Stock measures (backlog, waiting work orders) are taken at the end of the period; flow measures (cycle time, OTIF) use the lines "
    "received in the period.",
    "KPIs are defined once in the dbt seed `kpi_catalog.csv` and computed in the warehouse (`kpis.kpi_monthly_company`). "
    "This page recomputes them for any filter with the same SQL logic (`p2p.kpis.engine`); an automated contract test checks "
    "that both give identical company-level values. Approval KPIs (K09, K15) are measured at PO level and only shown without filters.")

with st.expander("KPI glossary"):
    st.dataframe(cat.rename(columns=str.title), hide_index=True, width="stretch")
footer()
