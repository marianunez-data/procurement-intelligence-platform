from ui import BRAND, ORIGIN_COLORS, explain, footer, go, header, insight, np, pd, plot, section, sql, st

header("Operations", "Supplier Performance", "Who carries the spend, who delivers on time and how predictable each supplier is.")
c1, c2 = st.columns([1, 2])
origin = c1.multiselect("Supplier origin", ["Local", "Foreign"], placeholder="Local and foreign", key="sup_org")
year = c2.radio("Deliveries in", ["All years", "2022", "2023", "2024", "2025"], horizontal=True, key="sup_year")
yf = "" if year == "All years" else f"and year(l.delivered_on) = {int(year)}"
of = "" if not origin else "and s.supplier_origin in (" + ",".join(f"'{o}'" for o in origin) + ")"

sup = sql(f"""
    with perf as (
        select l.supplier_id, count(*) as delivered_lines, sum(l.po_value_usd) as spend_usd,
               median(l.po_to_delivery_days) as p50_days, quantile_cont(l.po_to_delivery_days, 0.9) as p90_days,
               stddev_samp(l.po_to_delivery_days) / nullif(avg(l.po_to_delivery_days), 0) as lead_time_cv,
               avg(case when l.is_otif then 1.0 else 0.0 end) as otif,
               avg(case when l.is_on_time then 1.0 else 0.0 end) as on_time,
               avg(case when l.had_inspection_return then 1.0 else 0.0 end) as rejection_rate
        from marts.fct_requisition_line l where l.delivered_on is not null {yf} group by 1
    )
    select s.supplier_id, s.supplier_name, s.supplier_origin, s.country, s.quoted_lead_time_days, s.downpayment_required, p.*
    from marts.dim_supplier s join perf p using (supplier_id) where true {of}
    order by p.spend_usd desc
""")
sup = sup.loc[:, ~sup.columns.duplicated()]
sup["cum_share"] = sup.spend_usd.cumsum() / sup.spend_usd.sum()
sup["abc"] = np.where(sup.cum_share <= 0.7, "A", np.where(sup.cum_share <= 0.9, "B", "C"))
sup["tier"] = np.where(sup.otif >= 0.5, "Gold", np.where(sup.otif >= 0.25, "Silver", "Watch"))

a = sup[sup.abc == "A"]
speed = [f"{o.lower()} suppliers {sup[sup.supplier_origin == o].p50_days.median():.0f} days"
         for o in ["Foreign", "Local"] if (sup.supplier_origin == o).any()]
insight(f"<b>{len(a)} class-A suppliers carry 70% of the spend.</b> Of these, {(a.tier == 'Watch').sum()} are in the Watch tier "
        f"(OTIF below 25%). Median delivery time after PO approval: {', '.join(speed)}. "
        "Before penalising a supplier, check whether a late downpayment delayed its start (see Spend and Cash).")

c1, c2 = st.columns([1.3, 1])
with c1:
    section("Reliability against speed")
    fig = go.Figure()
    for o in ["Local", "Foreign"]:
        s = sup[sup.supplier_origin == o]
        fig.add_trace(go.Scatter(x=s.p50_days, y=s.otif, mode="markers", name=o, text=s.supplier_name,
                                 marker=dict(size=np.sqrt(s.spend_usd) / 60 + 6, color=ORIGIN_COLORS[o], line=dict(width=1.5, color="white"), opacity=0.85),
                                 customdata=np.c_[s.spend_usd / 1e6, s.delivered_lines],
                                 hovertemplate="<b>%{text}</b><br>P50 lead time %{x:.0f} days<br>OTIF %{y:.0%}<br>Spend USD %{customdata[0]:.2f}M<br>%{customdata[1]} lines<extra></extra>"))
    fig.add_hline(y=0.5, line_dash="dot", line_color=BRAND["muted"], annotation_text="Gold tier", annotation_position="top right")
    fig.add_hline(y=0.25, line_dash="dot", line_color=BRAND["muted"], annotation_text="Watch below", annotation_position="bottom right")
    fig.update_layout(height=420, xaxis_title="Median days from PO approval to delivery", yaxis_title="OTIF", yaxis_tickformat=".0%", hovermode="closest")
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})
with c2:
    section("Spend concentration (Pareto)")
    fig = go.Figure()
    fig.add_trace(go.Bar(x=list(range(1, len(sup) + 1)), y=sup.spend_usd / 1e6, name="Spend (USD M)", marker_color=BRAND["navy"]))
    fig.update_layout(height=420, xaxis_title="Suppliers ranked by spend", yaxis_title="Spend (USD million)", showlegend=False, bargap=0.15)
    fig.add_annotation(x=len(a), y=float(sup.spend_usd.max() / 1e6), text=f"Top {len(a)} = 70% of spend", showarrow=False, xanchor="left",
                       font=dict(color=BRAND["ink_2"]))
    fig.add_vline(x=len(a) + 0.5, line_dash="dot", line_color=BRAND["muted"])
    st.plotly_chart(fig, width="stretch", config={"displayModeBar": False})

section("Supplier scorecard")
table = sup[["supplier_name", "supplier_origin", "country", "abc", "tier", "spend_usd", "delivered_lines", "otif", "p50_days", "p90_days",
             "lead_time_cv", "rejection_rate", "quoted_lead_time_days", "downpayment_required"]]
st.dataframe(table.rename(columns={"supplier_name": "Supplier", "supplier_origin": "Origin", "country": "Country", "abc": "ABC", "tier": "Tier",
                                   "spend_usd": "Spend (USD)", "delivered_lines": "Lines", "otif": "OTIF", "p50_days": "P50 days",
                                   "p90_days": "P90 days", "lead_time_cv": "Variability (CV)", "rejection_rate": "Rejection rate",
                                   "quoted_lead_time_days": "Quoted days", "downpayment_required": "Downpayment"}),
             hide_index=True, width="stretch", height=380,
             column_config={"Spend (USD)": st.column_config.NumberColumn(format="compact"),
                            "Lines": st.column_config.NumberColumn(format="localized"),
                            "OTIF": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
                            "Rejection rate": st.column_config.NumberColumn(format="percent"),
                            "Variability (CV)": st.column_config.NumberColumn(format="%.2f"),
                            "P50 days": st.column_config.NumberColumn(format="%.0f"), "P90 days": st.column_config.NumberColumn(format="%.0f"),
                            "Quoted days": st.column_config.NumberColumn(format="%.0f"),
                            "Downpayment": st.column_config.CheckboxColumn()})

section("Supplier detail")
name = st.selectbox("Supplier", sup.supplier_name)
sid = sup.set_index("supplier_name").loc[name, "supplier_id"]
detail = sql("""
    select date_trunc('quarter', delivered_on) as quarter, count(*) as lines, avg(case when is_otif then 1.0 else 0.0 end) as otif,
           median(po_to_delivery_days) as p50, median(downpayment_days) as dp_days
    from marts.fct_requisition_line where supplier_id = ? and delivered_on is not null group by 1 having count(*) >= 5 order by 1
""", (sid,))
c1, c2 = st.columns(2)
with c1:
    fig = go.Figure(go.Scatter(x=detail.quarter, y=detail.otif, mode="lines+markers", line=dict(color=BRAND["navy"]),
                               customdata=detail.lines, hovertemplate="%{x|Q%q %Y}: OTIF %{y:.0%} on %{customdata} lines<extra></extra>"))
    section("OTIF by quarter")
    fig.update_layout(height=280, yaxis=dict(tickformat=".0%", range=[0, 1]))
    plot(fig)
with c2:
    fig = go.Figure()
    fig.add_trace(go.Bar(x=detail.quarter, y=detail.p50, name="Median lead time (days)", marker_color="#86b6ef"))
    if detail.dp_days.notna().any():
        fig.add_trace(go.Scatter(x=detail.quarter, y=detail.dp_days, name="Median downpayment wait (days)", line=dict(color="#eb6834", width=2)))
    section("Lead time and downpayment wait by quarter")
    fig.update_layout(height=280, yaxis_title="Days")
    plot(fig)
st.caption("Quarters with fewer than 5 delivered lines are left out, so a single early delivery does not show as 100%.")

explain(
    "Each bubble is a supplier: right means slower, higher means more reliable, size is spend. **Tiers** follow the supplier performance "
    "policy (Gold: OTIF of 50% or more; Watch: below 25%). **ABC** classes rank suppliers by cumulative spend (A = first 70%).",
    "OTIF counts a line as on time and in full when the complete quantity was delivered in one receipt on or before the promised date "
    "with no inspection return. The promised date is the supplier's quoted lead time counted from PO approval, so a late downpayment "
    "makes a supplier look late; the detail chart shows both effects side by side.")
footer()
