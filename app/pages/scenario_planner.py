import numpy as np

from ui import BRAND, SERIES, artifact, explain, footer, go, header, insight, pd, plot, section, st
from p2p.agent.tools import _baseline_state, future_exog_frame
from p2p.data import weekly_section
from p2p.forecasting.montecarlo import DemandSimulator, ProcessSimulator, Scenario

header("Forecasting and planning", "Scenario Planner", "Change how the process works and see the effect on backlog, deliveries and cash over the next 12 weeks, before deciding.")

PRESETS = {
    "Custom": {},
    "Digital approvals": {"approval_time": 50},
    "Finance service level for downpayments": {"downpayment_time": 50},
    "More buyer capacity": {"buyer_speed": 80},
    "Local sourcing push": {"local_share": 10},
    "FX crisis repeat": {"fx_days": 25},
    "Demand surge": {"demand": 20},
    "Improvement programme": {"approval_time": 50, "downpayment_time": 50, "buyer_speed": 80},
}
preset = st.selectbox("Start from a preset scenario", list(PRESETS),
                      help="A preset fills in the levers below. Adjust any lever, then press Run simulation.")
p = PRESETS[preset]
# The levers sit in a form: the simulation runs once when the user presses the button, not on every slider movement.
with st.form(f"levers_{preset}", border=True):
    c = st.columns(4)
    approval = c[0].slider("PO approval time (% of today)", 25, 200, p.get("approval_time", 100), 5)
    dp = c[1].slider("Downpayment processing time (% of today)", 25, 200, p.get("downpayment_time", 100), 5)
    buyer = c[2].slider("RFQ and quotation time (% of today)", 50, 150, p.get("buyer_speed", 100), 5)
    foreign_lt = c[3].slider("Foreign supplier lead time (% of today)", 70, 150, 100, 5)
    c = st.columns(4)
    local = c[0].slider("Local sourcing share (change in points)", -20, 30, p.get("local_share", 0), 1)
    demand = c[1].slider("Requisition volume (change in %)", -30, 50, p.get("demand", 0), 5)
    fx_days = c[2].slider("Extra days on foreign downpayments (FX stress)", 0, 45, p.get("fx_days", 0), 1)
    sims = c[3].select_slider("Simulations", options=[200, 500, 1000], value=500)
    st.form_submit_button("Run simulation", type="primary")

sc = Scenario("Scenario", buyer_speed=buyer / 100, approval_time=approval / 100, downpayment_time=dp / 100, foreign_lead_time=foreign_lt / 100,
              local_share_change=local / 100, demand_change=demand / 100, extra_downpayment_days_foreign=fx_days)


@st.cache_data(show_spinner="Running the Monte Carlo simulation...")
def simulate(levers: tuple, n: int):
    state, asof = _baseline_state()
    ws = weekly_section()
    fut = future_exog_frame(ws)
    out = {}
    for lbl, scen in [("Baseline", Scenario()), ("Scenario", Scenario("Scenario", *levers))]:
        arr = sum(DemandSimulator(ws).simulate(fut, n_sims=n, seed=5, demand_change=scen.demand_change).values())
        out[lbl] = ProcessSimulator(state, n_sims=n, seed=6).run(12, arr, scen)
    return out, asof


levers = (sc.buyer_speed, sc.approval_time, sc.downpayment_time, sc.foreign_lead_time, 1.0, sc.local_share_change, sc.demand_change,
          sc.extra_downpayment_days_foreign)
res, asof = simulate(levers, sims)
dates = pd.date_range(asof + pd.Timedelta(days=1), periods=12, freq="W-MON")
b, s = res["Baseline"], res["Scenario"]
d_open = np.median(s["open_lines"][-1]) - np.median(b["open_lines"][-1])
d_rec = s["receipts"].sum(0).mean() - b["receipts"].sum(0).mean()
d_cash = s["cash_out"].sum(0).mean() - b["cash_out"].sum(0).mean()
p_better = float(np.mean(s["open_lines"][-1] < b["open_lines"][-1]))

is_baseline = all(v == d for v, d in zip(levers, (1.0, 1.0, 1.0, 1.0, 1.0, 0.0, 0.0, 0.0)))
cols = st.columns(4)
cols[0].metric("Open lines in week 12 (median)", f"{np.median(s['open_lines'][-1]):,.0f}", None if is_baseline else f"{d_open:+,.0f} vs baseline", delta_color="inverse")
cols[1].metric("Lines received in 12 weeks", f"{s['receipts'].sum(0).mean():,.0f}", None if is_baseline else f"{d_rec:+,.0f} vs baseline")
cols[2].metric("Cash out in 12 weeks", f"USD {s['cash_out'].sum(0).mean() / 1e6:,.2f}M", None if is_baseline else f"USD {d_cash / 1e6:+,.2f}M vs baseline", delta_color="off")
cols[3].metric("Simulations with a smaller backlog", "n/a" if is_baseline else f"{p_better:.0%}")

direction = "reduces" if d_open < 0 else "increases"
if is_baseline:
    insight("This is <b>today's way of working</b>: about <b>" + f"{np.median(b['open_lines'][-1]):,.0f}" + " open lines</b> are expected in 12 weeks. "
            "Choose a preset or move a slider to compare a decision with this baseline.")
else:
    insight(f"Compared with today's way of working, this scenario <b>{direction} the open backlog by about {abs(d_open):,.0f} lines</b> after 12 weeks "
        f"and changes cash out by <b>USD {d_cash / 1e6:+,.2f} million</b>. In {p_better:.0%} of the paired simulations the backlog ends lower. "
        "Faster deliveries also mean earlier payments: check the cash effect with Finance before committing.")

section("Open backlog: baseline against scenario")
fig = go.Figure()
for lbl, r, col in [("Baseline", b, BRAND["muted"]), ("Scenario", s, SERIES[0])]:
    a = r["open_lines"]
    rgb = tuple(int(col[i:i + 2], 16) for i in (1, 3, 5))
    fig.add_trace(go.Scatter(x=list(dates) + list(dates[::-1]), y=list(np.quantile(a, 0.9, 1)) + list(np.quantile(a, 0.1, 1)[::-1]),
                             fill="toself", fillcolor=f"rgba{rgb + (0.15,)}", line=dict(width=0), showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=dates, y=np.median(a, 1), name=f"{lbl} (median, 80% band)", line=dict(color=col, width=2.5)))
fig.update_layout(height=360, yaxis_title="Open lines")
plot(fig)

c1, c2 = st.container(), st.container()
with c1:
    section("Weekly cash out")
    fig = go.Figure()
    for lbl, r, col in [("Baseline", b, BRAND["muted"]), ("Scenario", s, SERIES[0])]:
        fig.add_trace(go.Bar(x=dates, y=r["cash_out"].mean(1) / 1e3, name=lbl, marker_color=col))
    fig.update_layout(height=320, barmode="group", yaxis_title="USD thousand")
    plot(fig)
with c2:
    section("Reference: scenarios analysed in the study")
    ref = artifact("scenario_results")[["scenario", "backlog change vs baseline", "cash change vs baseline (USD M)"]]
    st.dataframe(ref.iloc[1:].rename(columns={"scenario": "Scenario", "backlog change vs baseline": "Backlog (lines)",
                                              "cash change vs baseline (USD M)": "Cash (USD M)"}), hide_index=True, width="stretch",
                 column_config={"Scenario": st.column_config.TextColumn(width="large"),
                                "Backlog (lines)": st.column_config.NumberColumn(format="%+.0f", help="Change in open lines after 12 weeks"),
                                "Cash (USD M)": st.column_config.NumberColumn(format="%+.2f", help="Change in cash out over 12 weeks")})

explain(
    "Sliders change how long each process stage takes, the share of new demand placed with local suppliers, the volume of requisitions "
    "and an FX stress on foreign downpayments. The baseline is today's process. Both runs use the same random numbers, so the difference "
    "reflects the decision rather than simulation noise.",
    "Process Monte Carlo (notebook 10): every open line on 28 December 2025 and every simulated new line travels through the remaining "
    "stages with durations drawn from the last 12 months, conditioned on the time already spent in the current stage, with shared "
    "regime uncertainty per simulation. Backtested on 2024 and 2025 for backlog and cash.")
footer()
