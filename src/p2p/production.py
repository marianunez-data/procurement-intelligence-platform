"""Production outputs: forecasts and predictions from the extraction date, exported for the dashboard and the agent.

Run after the warehouse and the notebooks:  python scripts/build_artifacts.py
"""
from __future__ import annotations

import json
import shutil

import duckdb
import numpy as np
import pandas as pd

from p2p.config import APP_DATA_DIR, DBT_DIR, DUCKDB_PATH, TABLES_DIR
from p2p.data import query, weekly_section

H = 12
DBT_RESULTS = DBT_DIR / "target" / "run_results.json"


def origin_week() -> pd.Timestamp:
    return pd.Timestamp(weekly_section().week_start.max())


def demand_forecast(n_sims: int = 4000) -> pd.DataFrame:
    """12-week requisition forecast with the recommended model (structural Monte Carlo, notebook 11).

    Sections, business units and the company come from the same simulations, so totals are coherent and their
    intervals are correct (quantiles of summed simulations, not sums of quantiles).
    """
    from p2p.agent.tools import future_exog_frame
    from p2p.forecasting.montecarlo import DemandSimulator
    ws = weekly_section()
    fut = future_exog_frame(ws, H)
    sims = DemandSimulator(ws).simulate(fut, n_sims=n_sims, seed=21)
    dates = pd.date_range(origin_week() + pd.Timedelta(weeks=1), periods=H, freq="W-MON")
    names = ws.drop_duplicates("section_id").set_index("section_id")
    groups = {sid: [sid] for sid in sims}
    for bu in names.business_unit.unique():
        groups[bu] = [s for s in sims if names.loc[s, "business_unit"] == bu]
    groups["Company"] = list(sims)
    rows = []
    for uid, members in groups.items():
        arr = sum(sims[m] for m in members)
        q = np.quantile(arr, [0.025, 0.1, 0.5, 0.9, 0.975], axis=1)
        level = "Section" if uid in sims else ("Company" if uid == "Company" else "Business unit")
        rows.append(pd.DataFrame({"unique_id": uid, "level": level, "ds": dates, "yhat": arr.mean(axis=1), "q0.025": q[0], "q0.1": q[1],
                                  "q0.5": q[2], "q0.9": q[3], "q0.975": q[4]}))
    out = pd.concat(rows, ignore_index=True)
    out["model"] = "Monte Carlo (structural demand)"
    out["section_name"] = out.unique_id.map(names.section_name).fillna(out.unique_id)
    return out


def process_forecast(n_sims: int = 1000) -> tuple[pd.DataFrame, dict]:
    """Monte Carlo baseline for backlog, receipts and cash out from the extraction date."""
    from p2p.agent.tools import future_exog_frame
    from p2p.forecasting.montecarlo import DemandSimulator, ProcessSimulator, build_state
    origin = origin_week()
    asof = origin + pd.Timedelta(days=6)
    ws = weekly_section()
    state = build_state(asof)
    arrivals = sum(DemandSimulator(ws).simulate(future_exog_frame(ws), n_sims=n_sims, seed=3).values())
    res = ProcessSimulator(state, n_sims=n_sims, seed=4).run(H, arrivals)
    dates = pd.date_range(origin + pd.Timedelta(weeks=1), periods=H, freq="W-MON")
    rows = []
    for metric in ["open_lines", "receipts", "cash_out"]:
        a = res[metric]
        q = np.quantile(a, [0.025, 0.1, 0.5, 0.9, 0.975], axis=1)
        rows.append(pd.DataFrame({"metric": metric, "ds": dates, "yhat": a.mean(axis=1), "q0.025": q[0], "q0.1": q[1],
                                  "q0.5": q[2], "q0.9": q[3], "q0.975": q[4]}))
    return pd.concat(rows, ignore_index=True), {"state": state, "result": res, "asof": asof}


def open_line_eta(mc: dict) -> pd.DataFrame:
    """ETA for every open line: survival model for approved POs, process simulation for earlier stages."""
    from p2p.survival import leadtime as lt
    state, res, asof = mc["state"], mc["result"], mc["asof"]
    ol = state.open_lines.reset_index(drop=True)
    days = res["line_receipt_days"]  # (lines, sims), NaN when the simulation cancelled the line
    age = (asof - ol.pr_created_on).dt.days.to_numpy()
    total = days + age[:, None]
    risk150 = np.nanmean(np.where(np.isnan(total), np.nan, total > 150), axis=1)
    p50_mc = np.nanquantile(days, 0.5, axis=1)
    p90_mc = np.nanquantile(days, 0.9, axis=1)
    out = ol[["pr_line_key", "section_id", "supplier_id", "supplier_origin", "po_number", "is_critical", "line_value_usd",
              "pr_created_on", "po_approved_on"]].copy()
    out["eta_p50"] = asof + pd.to_timedelta(np.round(p50_mc), "D")
    out["eta_p90"] = asof + pd.to_timedelta(np.round(p90_mc), "D")
    out["eta_method"] = "Monte Carlo (process)"
    # survival model for lines with an approved PO
    po = lt.po_lines()
    snap = lt.as_of(po, asof)
    model = lt.fit_models(snap)["Log-normal AFT"]
    approved = snap[snap.event == 0].copy()
    cq = lt.conditional_quantiles(model, approved, approved.duration.to_numpy())
    approved = approved.join(cq)
    approved["eta_p50_s"] = approved.po_approved_on + pd.to_timedelta(approved.p50_total, "D")
    approved["eta_p90_s"] = approved.po_approved_on + pd.to_timedelta(approved.p90_total, "D")
    # ageing risk from the survival model (validated in notebook 12): P(total > 150 days | still open)
    cols = lt.COVARIATES + lt.CATEGORY_DUMMIES
    times = np.arange(1, 721)
    sf = model.predict_survival_function(approved[cols], times=times).to_numpy()
    before = (approved.po_approved_on - approved.pr_created_on).dt.days.to_numpy()
    limit = np.clip(150 - before, 1, 720)
    e = np.clip(approved.duration.to_numpy(), 1, 720)
    idx = np.arange(len(approved))
    approved["risk_s"] = np.where(e >= limit, 1.0, sf[limit - 1, idx] / np.maximum(sf[e - 1, idx], 1e-9))
    m = out.merge(approved[["pr_line_key", "eta_p50_s", "eta_p90_s", "risk_s"]], on="pr_line_key", how="left")
    m["risk_over_150_days"] = risk150
    has = m.eta_p50_s.notna()
    m.loc[has, "eta_p50"] = m.loc[has, "eta_p50_s"]
    m.loc[has, "eta_p90"] = m.loc[has, "eta_p90_s"]
    m.loc[has, "risk_over_150_days"] = m.loc[has, "risk_s"]
    m.loc[has, "eta_method"] = "Survival (log-normal AFT)"
    m["age_days"] = age
    f = query("select pr_line_key, section_name, business_unit, lifecycle_status, short_text, category from marts.fct_requisition_line where is_open")
    s = query("select supplier_id, supplier_name from marts.dim_supplier")
    m = m.drop(columns=["eta_p50_s", "eta_p90_s", "risk_s"]).merge(f, on="pr_line_key", how="left").merge(s, on="supplier_id", how="left")
    m["supplier_name"] = m.supplier_name.fillna("Not yet sourced")
    m["po_number"] = m.po_number.astype("Int64").astype(str).replace("<NA>", None)
    return m


def shap_drivers() -> pd.DataFrame:
    """SHAP explanation of the 4-weeks-ahead LightGBM forecast made at the extraction date, per section."""
    import shap

    from p2p.forecasting import models_ml as mm
    origin, h = origin_week(), 4
    _, model = mm.fit_predict_horizon("LightGBM", h, origin)
    dm = mm.design_matrix(h)
    rows = dm[dm.origin_week == origin]
    ex = shap.TreeExplainer(model)
    sv = ex(rows[mm.FEATURES])
    out = []
    for i, (_, r) in enumerate(rows.iterrows()):
        base = float(np.exp(sv.base_values[i]))
        pred = float(model.predict(rows[mm.FEATURES].iloc[[i]])[0])
        for j, feat in enumerate(mm.FEATURES):
            out.append({"section_id": r.section_id, "feature": feat, "value": float(rows[feat].iloc[i]) if pd.notna(rows[feat].iloc[i]) else None,
                        "shap": float(sv.values[i, j]), "effect_pct": float(np.exp(sv.values[i, j]) - 1),
                        "abs_effect": abs(float(sv.values[i, j])), "baseline": base, "prediction": pred})
    return pd.DataFrame(out)


def export_app_database() -> None:
    """Copy the analytical schemas into a compact DuckDB file that ships with the app."""
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    target = APP_DATA_DIR / "p2p_app.duckdb"
    if target.exists():
        target.unlink()
    src = duckdb.connect(str(DUCKDB_PATH), read_only=True)
    dst = duckdb.connect(str(target))
    tables = src.execute("""
        select table_schema, table_name from information_schema.tables
        where table_schema in ('marts', 'kpis', 'reference')
           or (table_schema = 'intermediate' and table_name = 'int_po_approvals')
           or (table_schema = 'staging' and table_name in ('stg_fx_rates', 'stg_operations_weekly'))
    """).fetchall()
    for schema, name in tables:
        df = src.execute(f"select * from {schema}.{name}").df()
        dst.execute(f"create schema if not exists {schema}")
        dst.register("tmp_df", df)
        dst.execute(f"create table {schema}.{name} as select * from tmp_df")
        dst.unregister("tmp_df")
    src.close()
    dst.close()


def build_all() -> None:
    APP_DATA_DIR.mkdir(parents=True, exist_ok=True)
    print("demand forecast ...", flush=True)
    demand_forecast().to_parquet(APP_DATA_DIR / "demand_forecast.parquet", index=False)
    print("process forecast and ETAs ...", flush=True)
    pf, mc = process_forecast()
    pf.to_parquet(APP_DATA_DIR / "process_forecast.parquet", index=False)
    open_line_eta(mc).to_parquet(APP_DATA_DIR / "open_line_eta.parquet", index=False)
    print("SHAP drivers ...", flush=True)
    shap_drivers().to_parquet(APP_DATA_DIR / "shap_drivers.parquet", index=False)
    for f in ["arena_leaderboard.parquet", "arena_forecasts_test.parquet", "scorecard.parquet", "hierarchy_accuracy.parquet",
              "survival_validation.parquet", "scenario_results.parquet"]:
        if (TABLES_DIR / f).exists():
            shutil.copy(TABLES_DIR / f, APP_DATA_DIR / f)
    if (TABLES_DIR / "selection_cards.json").exists():
        shutil.copy(TABLES_DIR / "selection_cards.json", APP_DATA_DIR / "selection_cards.json")
    rr = DBT_RESULTS
    if rr.exists():
        res = json.loads(rr.read_text())["results"]
        tests = [{"name": r["unique_id"].split(".")[2], "status": r["status"], "seconds": round(r["execution_time"], 3)}
                 for r in res if r["unique_id"].startswith("test.")]
        (APP_DATA_DIR / "dbt_tests.json").write_text(json.dumps({"generated_at": json.loads(rr.read_text())["metadata"]["generated_at"], "tests": tests}, indent=1))
    print("app database ...", flush=True)
    export_app_database()
    (APP_DATA_DIR / "manifest.json").write_text(json.dumps({"origin_week": str(origin_week().date()), "built_at": pd.Timestamp.now().isoformat()}))
