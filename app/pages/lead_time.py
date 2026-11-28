from ui import BRAND, ORIGIN_COLORS, artifact, explain, footer, go, header, insight, np, pd, plot, section, sql, st

header("Forecasting and planning", "Lead-Time Predictor", "When will an open purchase order arrive? Expected and conservative dates for every open line, from a model validated against reality.")

eta = artifact("open_line_eta")
val = artifact("survival_validation")
c1, c2, c3 = st.columns([1.2, 1, 1])
ref = c1.text_input("Search by PO number or requisition line (for example 4500131250 or 1000117081-10)", "")
sec = c2.selectbox("Section", ["All sections"] + sorted(eta.section_name.dropna().unique().tolist()))
only_crit = c3.toggle("Critical lines only", value=False)
f = eta.copy()
if ref.strip():
    r = ref.strip()
    f = f[(f.po_number.astype(str) == r) | (f.pr_line_key == r)]
if sec != "All sections":
    f = f[f.section_name == sec]
if only_crit:
    f = f[f.is_critical]

aft = val[val.method.str.contains("AFT")].iloc[0]
naive = val[val.method.str.contains("Naive")].iloc[0]
insight(f"<b>{len(f):,} open lines</b> in scope. Expected arrival (P50) has a 50% chance of being met; the conservative date (P90) was met by "
        f"<b>{aft.p90_coverage:.0%}</b> of lines in the validation against real outcomes. The model's average error is {aft['MAE (days)']:.0f} days "
        f"against {naive['MAE (days)']:.0f} days for the usual average-of-delivered-lines approach, which promised dates {abs(naive['bias (days)']):.0f} days too early.")

if len(f) == 0:
    st.warning("No open line matches the search. The line may be received, cancelled or the reference may be mistyped.")
else:
    section("Open lines and predicted arrival")
    t = f.sort_values(["is_critical", "risk_over_150_days"], ascending=False)[[
        "pr_line_key", "po_number", "section_name", "short_text", "supplier_name", "supplier_origin", "lifecycle_status", "age_days",
        "eta_p50", "eta_p90", "risk_over_150_days", "eta_method", "is_critical"]]
    st.dataframe(t.rename(columns={"pr_line_key": "Line", "po_number": "PO", "section_name": "Section", "short_text": "Material",
                                   "supplier_name": "Supplier", "supplier_origin": "Origin", "lifecycle_status": "Status", "age_days": "Age (days)",
                                   "eta_p50": "Expected (P50)", "eta_p90": "Conservative (P90)", "risk_over_150_days": "Risk over 150 days",
                                   "eta_method": "Method", "is_critical": "Critical"}),
                 hide_index=True, width="stretch", height=360,
                 column_config={"Expected (P50)": st.column_config.DateColumn(format="DD MMM YYYY"),
                                "Conservative (P90)": st.column_config.DateColumn(format="DD MMM YYYY"),
                                "Risk over 150 days": st.column_config.ProgressColumn(format="percent", min_value=0, max_value=1)})

    line = st.selectbox("Line detail", t.pr_line_key.head(200))
    row = eta[eta.pr_line_key == line].iloc[0]
    hist = sql("select * from marts.fct_requisition_line where pr_line_key = ?", (line,)).iloc[0]
    steps = [("Requisition created", hist.pr_created_on), ("Released", hist.pr_released_on), ("RFQ issued", hist.rfq_created_on),
             ("PO created", hist.po_created_on), ("PO approved", hist.po_approved_on), ("Downpayment paid", hist.dp_paid_on)]
    done = [(n, pd.Timestamp(d)) for n, d in steps if pd.notna(d)]
    pred = [("Expected arrival (P50)", pd.Timestamp(row.eta_p50)), ("Conservative date (P90)", pd.Timestamp(row.eta_p90))]
    # One row per milestone, so labels never overlap even when several steps happen in the same week.
    names = [n for n, _ in done] + [n for n, _ in pred]
    start = done[0][1] if done else pred[0][1]
    fig = go.Figure()
    for n, d in done + pred:  # thin guide from the requisition date to each milestone
        fig.add_shape(type="line", x0=start, x1=d, y0=n, y1=n, line=dict(color=BRAND["grid"], width=2), layer="below")
    fig.add_trace(go.Scatter(x=[d for _, d in done], y=[n for n, _ in done], mode="markers+text", name="Completed step",
                             text=[d.strftime("%d %b %Y") for _, d in done], textposition="middle right", textfont=dict(size=11),
                             marker=dict(size=11, color=BRAND["navy"]), hovertemplate="%{y}: %{x|%d %b %Y}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[d for _, d in pred], y=[n for n, _ in pred], mode="markers+text", name="Prediction",
                             text=[d.strftime("%d %b %Y") for _, d in pred], textposition="middle left", textfont=dict(size=11),
                             marker=dict(size=13, symbol="diamond", color=[ORIGIN_COLORS["Foreign"], ORIGIN_COLORS["Local"]]),
                             hovertemplate="%{y}: %{x|%d %b %Y}<extra></extra>"))
    fig.add_vline(x=pd.Timestamp("2025-12-31"), line_dash="dot", line_color=BRAND["muted"])
    fig.add_annotation(x=pd.Timestamp("2025-12-31"), y=1.0, yref="paper", text="Today (extraction date)", showarrow=False,
                       font=dict(size=11, color=BRAND["ink_2"]), xanchor="center", yanchor="bottom")
    pad = pd.Timedelta(days=30)
    fig.update_layout(height=80 + 36 * len(names), showlegend=False, margin=dict(l=10, r=20, t=30, b=30),
                      yaxis=dict(categoryorder="array", categoryarray=names[::-1], title=None, showgrid=False),
                      xaxis=dict(range=[start - pad, max(d for _, d in pred) + pad], title=None))
    section(f"Line {line}: journey and predicted arrival")
    plot(fig)
    st.caption(f"{row.short_text} for {row.section_name}, supplier {row.supplier_name} ({row.supplier_origin}). Status: {row.lifecycle_status}. "
               f"Probability of exceeding 150 days since the requisition: {row.risk_over_150_days:.0%}. Method: {row.eta_method}.")

section("How long do suppliers take? (Kaplan-Meier, all approved PO lines)")


@st.cache_data
def km_curves():
    from p2p.survival import leadtime as lt
    snap = lt.as_of(lt.po_lines(), "2025-12-31")
    out = {}
    for o, k in lt.kaplan_meier(snap).items():
        s = k.survival_function_.iloc[:, 0]
        out[o] = (s.index.to_numpy(), s.to_numpy())
    return out


fig = go.Figure()
for o, (x, y) in km_curves().items():
    fig.add_trace(go.Scatter(x=x, y=y, name=o, line=dict(color=ORIGIN_COLORS[o], width=2.5, shape="hv")))
fig.update_layout(height=320, xaxis=dict(title="Days since PO approval", range=[0, 300]), yaxis=dict(title="Share not yet delivered", tickformat=".0%"))
plot(fig)

explain(
    "**P50** is the date by which the line has a 50% chance of arriving; **P90** is a conservative date with a 90% chance. Promise P90 "
    "for critical equipment. **Risk over 150 days** is the probability that the line will have been open more than 150 days since the "
    "requisition when it arrives. The Kaplan-Meier curve shows the share of lines still undelivered after a number of days.",
    "Lines with an approved PO use a log-normal accelerated-failure-time survival model (covariates: origin, downpayment, value, quoted "
    "lead time, criticality, FX-crisis period, category), conditioned on the time already waited, because open orders are censored "
    "observations. Earlier stages use the process Monte Carlo. Validated in notebook 12 against deliveries that happened after the "
    "extraction date: C-index 0.88, P90 met by 95.5% of lines, ageing-risk AUC 0.92.")
footer()
