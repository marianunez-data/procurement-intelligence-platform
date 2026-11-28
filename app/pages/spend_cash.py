from ui import BRAND, ORIGIN_COLORS, SERIES, artifact, explain, fan_chart, footer, go, header, insight, kpi_card, pd, plot, section, sql, st

header("Operations", "Spend and Cash", "Where the money goes, when it leaves, and how the currency crisis changed the cost of imported parts.")

cash = sql("""
    select paid_week_start as ds, payment_type, supplier_origin, sum(amount_usd) as amount
    from marts.fct_payment where paid_week_start between '2022-01-03' and '2025-12-22' group by all order by 1
""")
weekly = cash.groupby("ds").amount.sum().reset_index(name="y")
pf = artifact("process_forecast")
fc = pf[pf.metric == "cash_out"]
dp_pending = sql("""select count(distinct po_number) as pos, sum(line_value_usd) as value from marts.fct_requisition_line
                    where dp_required and po_approved_on is not null and dp_paid_on is null and cancelled_on is null and gr_posted_on is null""")
y25 = weekly[weekly.ds >= "2025-01-01"].y.sum()
y24 = weekly[(weekly.ds >= "2024-01-01") & (weekly.ds < "2025-01-01")].y.sum()

c = st.columns(4)
with c[0]:
    kpi_card("Cash out 2025", y25, "USD", None, None, y25 - y24, "neutral")
with c[1]:
    kpi_card("Forecast cash out, next 4 weeks", fc.yhat.head(4).sum(), "USD")
with c[2]:
    kpi_card("Forecast cash out, next 12 weeks", fc.yhat.sum(), "USD")
with c[3]:
    kpi_card("POs awaiting downpayment", float(dp_pending.pos.iloc[0]), "POs", 60, "On target" if dp_pending.pos.iloc[0] <= 60 else "At risk")

insight(f"Finance should plan about <b>USD {fc.yhat.head(4).sum() / 1e6:,.2f} million</b> of payments in the next 4 weeks "
        f"(80% range USD {fc['q0.1'].head(4).sum() / 1e6:,.2f}M to {fc['q0.9'].head(4).sum() / 1e6:,.2f}M, summed weekly bounds) and about "
        f"<b>USD {fc.yhat.sum() / 1e6:,.1f} million</b> over 12 weeks. The forecast comes from the process simulation, which knows "
        "which orders are about to be delivered and which downpayments are due; it was the most accurate cash model on 2025 (13% error).")

section("Weekly cash out: history and 12-week forecast")
plot(fan_chart(weekly[weekly.ds >= "2024-07-01"], fc, "", "USD"))

c1, c2 = st.columns(2)
with c1:
    section("Spend by business unit and year")
    sp = sql("""select year(po_created_on) as year, business_unit, sum(po_value_usd) / 1e6 as spend
               from marts.fct_requisition_line where po_created_on >= '2022-01-01' group by all order by 1""")
    fig = go.Figure()
    for i, bu in enumerate(["Port Operations", "Fleet and Workshop", "Power Generation", "Marine Services"]):
        s = sp[sp.business_unit == bu]
        fig.add_trace(go.Bar(x=s.year.astype(str), y=s.spend, name=bu, marker_color=SERIES[i]))
    fig.update_layout(barmode="group", height=360, yaxis_title="USD million", bargap=0.25)
    plot(fig)
with c2:
    section("Cost of foreign payments in local currency")
    fxq = sql("""
        select date_trunc('quarter', p.paid_on) as quarter, sum(p.amount_usd) / 1e6 as usd_m, sum(p.amount_usd * fx.lcu_per_usd) / 1e9 as lcu_bn
        from marts.fct_payment p asof join staging.stg_fx_rates fx on p.paid_on >= fx.rate_date
        where p.supplier_origin = 'Foreign' and p.paid_on >= '2022-01-01' group by 1 order by 1
    """)
    base_usd, base_lcu = fxq.usd_m.iloc[0], fxq.lcu_bn.iloc[0]
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=fxq.quarter, y=fxq.usd_m / base_usd * 100, name="In USD", line=dict(color=SERIES[0], width=2.5)))
    fig.add_trace(go.Scatter(x=fxq.quarter, y=fxq.lcu_bn / base_lcu * 100, name="In local currency", line=dict(color=SERIES[1], width=2.5)))
    fig.update_layout(height=360, yaxis_title="Index (Q1 2022 = 100)")
    plot(fig)

section("Cash by payment type and origin, last 12 months")
last = cash[cash.ds >= "2025-01-01"].groupby(["payment_type", "supplier_origin"]).amount.sum().unstack(fill_value=0) / 1e6
last.index = [{"DOWNPAYMENT": "Downpayments", "FINAL": "Final payments"}.get(i, str(i).title()) for i in last.index]
last.index.name = "Payment type"
last["Total"] = last.sum(axis=1)
last.loc["Total"] = last.sum()
st.dataframe(last.rename(columns=lambda c: f"{c} (USD M)"), width="stretch",
             column_config={c: st.column_config.NumberColumn(format="%.2f") for c in [f"{x} (USD M)" for x in last.columns]})

explain(
    "Cash out is the sum of downpayments (paid before the supplier starts) and final payments (due after goods receipt according to "
    "payment terms). The forecast band shows where 80% and 95% of 1,000 simulated futures fall. The currency chart indexes the cost of "
    "foreign payments to the first quarter of 2022: the gap between the two lines is the effect of the devaluation.",
    "Payments come from `fct_payment`. Local-currency cost uses an ASOF join to the exchange rate in force on each payment date. The "
    "forecast is the process Monte Carlo started from the pipeline on 28 December 2025 (notebook 10).")
footer()
