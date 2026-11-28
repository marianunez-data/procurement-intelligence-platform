import json

from ui import BRAND, SERIES, artifact, explain, footer, go, header, insight, np, pd, plot, section, sections, st
from p2p.config import APP_DATA_DIR
from p2p.forecasting.selection import DEFAULT_WEIGHTS

header("Forecasting and planning", "Forecast Arena", "Seventeen forecasting approaches tested on the same unseen year. Pick the target, compare, and choose with your own priorities.")

lb = artifact("arena_leaderboard")
fc_all = artifact("arena_forecasts_test")
targets = {"Requisition lines by section": "inflow", "Open backlog (company)": "open_lines", "Weekly cash out (company)": "cash_out_usd"}
c1, c2 = st.columns([2, 1])
label = c1.radio("Target", list(targets), horizontal=True)
split = c2.radio("Evaluation", ["Test 2025", "Validation 2024"], horizontal=True)
arena = targets[label]
board = lb[(lb.arena == arena) & (lb.split == ("test" if split == "Test 2025" else "validation"))].sort_values("MASE").reset_index(drop=True)
best = board.iloc[0]
insight(f"<b>{best.model}</b> is the most accurate on {split.lower()} for {label.lower()} (MASE {best.MASE:.3f}, WAPE {best.WAPE:.1%}). "
        f"A MASE below 1 means better than the seasonal-naive benchmark. "
        f"{'Several top models are statistically tied (Diebold-Mariano test), so the scorecard below weighs the other criteria.' if arena == 'inflow' else ''}")

section("Leaderboard")
fig = go.Figure(go.Bar(y=board.model, x=board.MASE, orientation="h", marker_color=[BRAND["navy"] if i == 0 else "#86b6ef" for i in range(len(board))],
                       text=[f"{v:.3f}" for v in board.MASE], textposition="outside"))
fig.add_vline(x=1, line_dash="dot", line_color=BRAND["muted"])
fig.update_layout(height=max(320, 28 * len(board)), yaxis=dict(autorange="reversed"), margin=dict(l=8, r=40), hovermode=False,
                  xaxis=dict(title="MASE (lower is better)", range=[0, float(board.MASE.max()) * 1.12]))
fig.add_annotation(x=1, y=1.0, yref="paper", text="Seasonal-naive level", showarrow=False, yanchor="bottom",
                   font=dict(size=11, color=BRAND["ink_2"]))
plot(fig)
cols = ["model", "MASE", "WAPE", "Bias", "CRPS", "Coverage80", "Coverage95", "seconds"]
st.dataframe(board[[c for c in cols if c in board]].rename(columns={"model": "Model", "Coverage80": "80% coverage", "Coverage95": "95% coverage", "seconds": "Seconds"}),
             hide_index=True, width="stretch",
             column_config={"WAPE": st.column_config.NumberColumn(format="%.3f"), "Bias": st.column_config.NumberColumn(format="%.3f"),
                            "MASE": st.column_config.NumberColumn(format="%.3f"), "CRPS": st.column_config.NumberColumn(format="%.1f"),
                            "80% coverage": st.column_config.NumberColumn(format="%.2f"), "95% coverage": st.column_config.NumberColumn(format="%.2f"),
                            "Seconds": st.column_config.NumberColumn(format="%.0f")})

section("Forecast against actual, 2025")
f = fc_all[fc_all.arena == arena]
c1, c2, c3 = st.columns(3)
models = c1.multiselect("Models (up to 4)", sorted(f.model.unique()), default=board.model.head(2).tolist(), max_selections=4,
                        help="Compare up to four models at a time so the chart stays readable.")
series = sorted(f.unique_id.unique())
names = {r.section_id: r.section_name for r in sections().itertuples()}
uid = c2.selectbox("Series", series, format_func=lambda u: names.get(u, u)) if len(series) > 1 else series[0]
origin = c3.selectbox("Forecast origin", sorted(f.cutoff.unique()), format_func=lambda d: pd.Timestamp(d).strftime("%d %b %Y"))
g = f[(f.unique_id == uid) & (f.cutoff == origin)]
fig = go.Figure()
act = f[(f.unique_id == uid)].drop_duplicates("ds").sort_values("ds")
act = act[(act.ds >= pd.Timestamp(origin) - pd.Timedelta(weeks=8)) & (act.ds <= pd.Timestamp(origin) + pd.Timedelta(weeks=12))]
fig.add_trace(go.Scatter(x=act.ds, y=act.y, name="Actual", line=dict(color=BRAND["ink"], width=2)))
for i, m in enumerate(models):
    s = g[g.model == m].sort_values("ds")
    fig.add_trace(go.Scatter(x=pd.concat([s.ds, s.ds[::-1]]), y=pd.concat([s["q0.9"], s["q0.1"][::-1]]), fill="toself", line=dict(width=0),
                             fillcolor=f"rgba({int(SERIES[i][1:3], 16)},{int(SERIES[i][3:5], 16)},{int(SERIES[i][5:7], 16)},0.15)", showlegend=False, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=s.ds, y=s.yhat, name=m, line=dict(color=SERIES[i], width=2.5)))
fig.add_vline(x=pd.Timestamp(origin), line_dash="dot", line_color=BRAND["muted"])
fig.update_layout(height=420)
st.caption(f"{names.get(uid, uid)}: 12-week forecasts from {pd.Timestamp(origin).strftime('%d %b %Y')} with 80% intervals. "
           "The dotted line marks the forecast origin.")
plot(fig)

if arena == "inflow":
    section("Decision scorecard: set your own priorities")
    sc = artifact("scorecard").set_index("model")
    cols = st.columns(6)
    w = {k: cols[i].slider(k, 0, 100, int(v * 100), 5, key=f"w_{k}") for i, (k, v) in enumerate(DEFAULT_WEIGHTS.items())}
    tot = sum(w.values()) or 1
    sc["Your score"] = sum(sc[k] * v for k, v in w.items()) / tot
    ranked = sc.sort_values("Your score", ascending=False)
    fig = go.Figure(go.Bar(y=ranked.index, x=ranked["Your score"], orientation="h", marker_color=[BRAND["navy"] if i == 0 else "#86b6ef" for i in range(len(ranked))],
                           text=[f"{v:.0f}" for v in ranked["Your score"]], textposition="outside"))
    fig.update_layout(height=520, yaxis=dict(autorange="reversed"), xaxis=dict(range=[0, 110], title="Weighted score (0 to 100)"), hovermode=False)
    plot(fig)
    st.caption(f"With these weights the recommended model is **{ranked.index[0]}**. Criteria scores (0 to 100) are in the table.")
    st.dataframe(ranked[["Accuracy", "Uncertainty", "Robustness", "Explainability", "Cost", "Maintainability", "Your score"]]
                 .rename_axis("Model"), width="stretch",
                 column_config={c: st.column_config.NumberColumn(format="%.0f") for c in
                                ["Accuracy", "Uncertainty", "Robustness", "Explainability", "Cost", "Maintainability", "Your score"]})

section("Model selection cards")
cards = json.loads((APP_DATA_DIR / "selection_cards.json").read_text())
for i in range(0, len(cards), 2):
    cc = st.columns(2)
    for col, card in zip(cc, cards[i:i + 2]):
        with col.container(border=True):
            st.markdown(f"**{card['use_case']}**")
            st.markdown(f"Recommended: **{card['recommended']}**")
            st.caption(card["why"])
            st.caption(f"Evidence: {card['evidence']}  |  Fallback: {card['fallback']}")

explain(
    "**MASE** compares the average error with the in-sample error of a seasonal-naive forecast (below 1 is better). **WAPE** is the total "
    "absolute error as a share of actual volume. **Coverage** shows how often the actual value fell inside the 80% or 95% interval; "
    "good models are close to 0.80 and 0.95. **CRPS** scores the whole forecast distribution.",
    "Rolling-origin backtests: 11 origins in 2024 (validation, used to choose and tune models) and 10 origins in 2025 (test, used once). "
    "Each origin forecasts 12 weeks ahead with an expanding training window. The scorecard combines accuracy, uncertainty, robustness "
    "(worst quarter), explainability and maintainability (expert ratings) and compute cost. Details in notebooks 06 to 11.")
footer()
