"""Lead-time prediction with survival analysis.

The question "when will this PO arrive?" has a trap: the purchase orders that are still open
are exactly the slow ones. Training only on delivered lines (the usual approach) learns from
the fast ones and is optimistic. Survival models treat open lines as right-censored
observations ("not delivered after N days, yet") and remove that bias.
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from lifelines import CoxPHFitter, KaplanMeierFitter, LogNormalAFTFitter, WeibullAFTFitter
from lifelines.utils import concordance_index

from p2p.config import CFG, DATA_DIR
from p2p.data import query

COVARIATES = ["is_foreign", "dp_required", "log_value", "quoted_lead_time_days", "is_critical", "fx_crisis", "after_policy"]
CATEGORY_DUMMIES = ["cat_Electronics and Controls", "cat_Engine Parts", "cat_Hydraulics", "cat_Consumables", "cat_Safety and PPE"]


def po_lines() -> pd.DataFrame:
    """Approved PO lines with lead time PO approval -> delivery and the covariates known at approval."""
    df = query("""
        select l.pr_line_key, l.po_number, l.supplier_id, s.supplier_name, l.supplier_origin, l.category, l.section_id,
               l.business_unit, l.is_critical, l.dp_required, l.po_value_usd, l.quoted_lead_time_days,
               l.po_approved_on, l.delivered_on, l.promised_date, l.pr_created_on, l.cancelled_on
        from marts.fct_requisition_line l
        left join marts.dim_supplier s using (supplier_id)
        where l.po_approved_on is not null and l.supplier_origin in ('Local', 'Foreign')
          and l.cancelled_on is null
    """)
    for c in ["po_approved_on", "delivered_on", "promised_date", "pr_created_on"]:
        df[c] = pd.to_datetime(df[c])
    fx = CFG.shock("FX liquidity crisis")
    df["is_foreign"] = (df.supplier_origin == "Foreign").astype(int)
    df["dp_required"] = df.dp_required.fillna(False).astype(int)
    df["is_critical"] = df.is_critical.astype(int)
    df["log_value"] = np.log1p(df.po_value_usd.clip(lower=0))
    df["fx_crisis"] = df.po_approved_on.between(fx.start, fx.end).astype(int)
    df["after_policy"] = (df.po_approved_on >= CFG.policy_change_date).astype(int)
    for c in CATEGORY_DUMMIES:
        df[c] = (df.category == c.replace("cat_", "")).astype(int)
    return df


def as_of(df: pd.DataFrame, asof: str | pd.Timestamp) -> pd.DataFrame:
    """Survival view at a date: duration and event flag using only what was known then."""
    asof = pd.Timestamp(asof)
    d = df[df.po_approved_on <= asof].copy()
    delivered = d.delivered_on.notna() & (d.delivered_on <= asof)
    end = d.delivered_on.where(delivered, asof)
    d["duration"] = (end - d.po_approved_on).dt.days.clip(lower=1)
    d["event"] = delivered.astype(int)
    return d


def fit_models(train: pd.DataFrame, penalizer: float = 0.01) -> dict:
    cols = COVARIATES + CATEGORY_DUMMIES
    data = train[cols + ["duration", "event"]]
    models = {
        "Cox PH": CoxPHFitter(penalizer=penalizer).fit(data, "duration", "event"),
        "Weibull AFT": WeibullAFTFitter(penalizer=penalizer).fit(data, "duration", "event"),
        "Log-normal AFT": LogNormalAFTFitter(penalizer=penalizer).fit(data, "duration", "event"),
    }
    return models


def predict_quantiles(model, X: pd.DataFrame, qs=(0.5, 0.9)) -> pd.DataFrame:
    """Lead-time quantiles in days. Probability of delivery by t is 1 - S(t); quantile p solves S(t) = 1 - p."""
    cols = COVARIATES + CATEGORY_DUMMIES
    out = {}
    for q in qs:
        out[f"p{int(q * 100)}"] = model.predict_percentile(X[cols], p=1 - q).to_numpy()
    return pd.DataFrame(out, index=X.index)


def conditional_quantiles(model, X: pd.DataFrame, elapsed: np.ndarray, qs=(0.5, 0.9), grid_max: int = 720) -> pd.DataFrame:
    """Remaining-time quantiles for lines that have already waited `elapsed` days.

    Uses S(t | T > e) = S(t) / S(e) on a daily grid.
    """
    cols = COVARIATES + CATEGORY_DUMMIES
    times = np.arange(1, grid_max + 1)
    sf = model.predict_survival_function(X[cols], times=times).to_numpy()  # (times, n)
    e_idx = np.clip(np.asarray(elapsed, int) - 1, 0, grid_max - 1)
    s_e = sf[e_idx, np.arange(sf.shape[1])]
    cond = sf / np.maximum(s_e, 1e-9)
    out = {}
    for q in qs:
        target = 1 - q
        hit = (cond <= target) & (times[:, None] > np.asarray(elapsed)[None, :])
        first = np.where(hit.any(axis=0), hit.argmax(axis=0), grid_max - 1)
        out[f"p{int(q * 100)}_total"] = times[first]
    return pd.DataFrame(out, index=X.index)


def c_index(model, test: pd.DataFrame) -> float:
    cols = COVARIATES + CATEGORY_DUMMIES
    if isinstance(model, CoxPHFitter):
        risk = -model.predict_partial_hazard(test[cols]).to_numpy()
    else:
        risk = model.predict_median(test[cols]).to_numpy()
    return float(concordance_index(test.duration, risk, test.event))


def kaplan_meier(d: pd.DataFrame, group: str = "supplier_origin") -> dict:
    out = {}
    for g, sub in d.groupby(group):
        out[g] = KaplanMeierFitter(label=str(g)).fit(sub.duration, sub.event)
    return out


def ground_truth_leadtimes() -> pd.DataFrame:
    """Actual delivery dates including those AFTER the extraction date (kept by the simulator
    only for validation; never used for training)."""
    t = pd.read_parquet(DATA_DIR / "ground_truth" / "lifecycle_uncensored.parquet",
                        columns=["pr_number", "pr_item", "delivered_on", "po_approved_on", "cancelled_on"])
    t["pr_line_key"] = t.pr_number.astype(str) + "-" + (t.pr_item * 10).astype(str)
    return t[["pr_line_key", "delivered_on", "po_approved_on", "cancelled_on"]].rename(
        columns={"delivered_on": "true_delivered_on", "po_approved_on": "true_po_approved_on", "cancelled_on": "true_cancelled_on"})
