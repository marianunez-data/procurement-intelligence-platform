from ui import (BRAND, ORIGIN_COLORS, artifact, explain, fan_chart, footer, go, header, insight, kpi_card, np, pd, plot, scope_filter,
                section, shock_shapes, sql, st)

header("Operations", "Backlog and Ageing", "How many requisition lines are open, how old they are, where they are stuck and where the backlog is heading.")
flt = scope_filter("backlog")
w, p = flt.where("l")
wb = w.replace("l.", "b.")

weekly = sql(f"""
    select b.week_start, b.supplier_origin, sum(b.open_lines) as open_lines, sum(b.open_aged_90) as aged_90, sum(b.open_aged_150) as aged_150,
           sum(b.created_lines) as created, sum(b.received_lines + b.cancelled_lines) as closed
    from marts.fct_backlog_weekly b where true {wb} group by all order by 1
""", tuple(p))
tot = weekly.groupby("week_start")[["open_lines", "aged_90", "aged_150", "created", "closed"]].sum()
last, prev = tot.iloc[-1], tot.iloc[-5]

# growth streak (gaps and islands) on the filtered series
grew = tot.open_lines.diff() > 0
streak = 0
for g in grew[::-1]:
    if g:
        streak += 1
    else:
        break

c = st.columns(4)
with c[0]:
    kpi_card("Open lines (week of 22 Dec 2025)", last.open_lines, "lines", None, None, last.open_lines - prev.open_lines, "lower_is_better")
with c[1]:
    kpi_card("Aged over 90 days", last.aged_90 / last.open_lines, "%", 0.30, "On target" if last.aged_90 / last.open_lines <= .3 else "At risk")
with c[2]:
    kpi_card("Aged over 150 days", last.aged_150 / last.open_lines, "%", 0.10, "On target" if last.aged_150 / last.open_lines <= .1 else "At risk")
with c[3]:
    kpi_card("Consecutive weeks of growth", streak, "weeks", None, "Off target" if streak >= 5 else "On target")

eta = artifact("open_line_eta")
if flt.business_units:
    eta = eta[eta.business_unit.isin(flt.business_units)]
if flt.sections:
    eta = eta[eta.section_name.isin(flt.sections)]
if flt.origins:
    eta = eta[eta.supplier_origin.isin(flt.origins)]
stuck = eta[eta.lifecycle_status.isin(["Not Edited", "RFQ Created"]) & (eta.age_days > 60)]
insight(f"The backlog holds <b>{len(eta):,} open lines</b> worth <b>USD {eta.line_value_usd.sum() / 1e6:,.2f} million</b>. "
        f"{(eta.supplier_origin == 'Foreign').mean():.0%} of them are with foreign suppliers. "
        f"<b>{len(stuck)}</b> lines have waited more than 60 days without a purchase order and should be re-sourced or cancelled. "
        f"{'The backlog has grown ' + str(streak) + ' weeks in a row: escalate.' if streak >= 5 else 'There is no sustained growth streak (alert threshold: 5 weeks).'}")

section("Open backlog over time by supplier origin")
fig = go.Figure()
for o in ["Not Sourced", "Local", "Foreign", "Unknown"]:
    s = weekly[weekly.supplier_origin == o]
    if len(s) and s.open_lines.sum() > 0:
        fig.add_trace(go.Scatter(x=s.week_start, y=s.open_lines, stackgroup="one", name=o, line=dict(width=0.5, color=ORIGIN_COLORS[o])))
shock_shapes(fig)
fig.update_layout(height=380, yaxis_title="Open lines", margin=dict(t=50))
plot(fig)

col1, col2 = st.columns(2)
with col1:
    section("Age profile of open lines")
    bins = [0, 30, 60, 90, 150, 10000]
    labels = ["0-30", "31-60", "61-90", "91-150", "over 150"]
    eta["age_bucket"] = pd.cut(eta.age_days, bins=bins, labels=labels, include_lowest=True)
    ab = eta.groupby(["age_bucket", "supplier_origin"], observed=False).size().unstack(fill_value=0)
    fig = go.Figure()
    for o in [x for x in ["Not Sourced", "Local", "Foreign", "Unknown"] if x in ab]:
        fig.add_trace(go.Bar(x=ab.index.astype(str), y=ab[o], name=o, marker_color=ORIGIN_COLORS[o]))
    fig.update_layout(barmode="stack", height=340, xaxis_title="Days since requisition", yaxis_title="Open lines", bargap=0.25)
    plot(fig)
with col2:
    section("Where the open lines are stuck")
    st_ = eta.groupby("lifecycle_status").agg(lines=("pr_line_key", "count"), median_age=("age_days", "median")).reindex(
        ["Not Edited", "RFQ Created", "Awaiting Approval", "Awaiting Downpayment", "Awaiting Delivery"]).dropna()
    fig = go.Figure(go.Bar(y=st_.index, x=st_.lines, orientation="h", marker_color=BRAND["navy"],
                           text=[f"{n:,.0f} lines, median {a:.0f} days" for n, a in zip(st_.lines, st_.median_age)], textposition="auto"))
    fig.update_layout(height=340, yaxis=dict(autorange="reversed"), xaxis_title="Open lines")
    plot(fig)

if not (flt.business_units or flt.sections or flt.origins):
    section("Backlog forecast for the next 12 weeks (Monte Carlo)")
    pf = artifact("process_forecast")
    fc = pf[pf.metric == "open_lines"]
    hist = tot.reset_index().rename(columns={"week_start": "ds", "open_lines": "y"})
    hist = hist[hist.ds >= "2025-01-01"]
    plot(fan_chart(hist, fc, "Open lines: actual and simulated", "Open lines"))
    st.caption(f"Expected open lines in 12 weeks: {fc.yhat.iloc[-1]:,.0f} (80% range {fc['q0.1'].iloc[-1]:,.0f} to {fc['q0.9'].iloc[-1]:,.0f}).")

section("Action list: highest risk of exceeding 150 days")
show = eta.sort_values(["is_critical", "risk_over_150_days", "age_days"], ascending=[False, False, False]).head(25)
show = show[["pr_line_key", "po_number", "section_name", "supplier_name", "supplier_origin", "lifecycle_status", "age_days", "is_critical",
             "eta_p50", "eta_p90", "risk_over_150_days", "line_value_usd"]].rename(columns={
    "pr_line_key": "Line", "po_number": "PO", "section_name": "Section", "supplier_name": "Supplier", "supplier_origin": "Origin",
    "lifecycle_status": "Status", "age_days": "Age (days)", "is_critical": "Critical", "eta_p50": "ETA P50", "eta_p90": "ETA P90",
    "risk_over_150_days": "Risk over 150 days", "line_value_usd": "Value (USD)"})
st.dataframe(show, hide_index=True, width="stretch", column_config={
    "Risk over 150 days": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1),
    "ETA P50": st.column_config.DateColumn(format="DD MMM YYYY"), "ETA P90": st.column_config.DateColumn(format="DD MMM YYYY"),
    "Value (USD)": st.column_config.NumberColumn(format="%.0f")})
st.download_button("Download the full open-line list (CSV)", eta.to_csv(index=False).encode(), "p2p_open_lines.csv", "text/csv")

explain(
    "**Open lines** are requisition lines neither received nor cancelled at the end of the week. **Not Sourced** lines have no purchase "
    "order yet. The action list ranks critical lines first, then by the probability of exceeding 150 days since the requisition. "
    "ETA P50 is the date by which the line has a 50% chance of arriving; P90 is a conservative date (90% chance).",
    "Weekly backlog comes from the dbt model `fct_backlog_weekly`, a range join of every line against a week spine, checked by a "
    "stock-and-flow test. ETAs come from a log-normal survival model for lines with an approved PO (which treats still-open lines as "
    "censored) and from the process Monte Carlo for earlier stages. Risk is the share of 1,000 simulations in which the line passes "
    "150 days. The growth alert uses a gaps-and-islands rule (5 consecutive weeks).")
footer()
