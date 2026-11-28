"""Shared design system for the dashboard: styling, layout blocks, KPI cards, filters, charts and cached data."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
import plotly.graph_objects as go  # noqa: E402
import streamlit as st  # noqa: E402

from p2p.config import APP_DATA_DIR, CFG  # noqa: E402
from p2p.data import query  # noqa: E402
from p2p.viz.theme import BRAND, ORIGIN_COLORS, SERIES, STATUS, plotly_template  # noqa: E402

plotly_template()
PLOT_CONFIG = {"displayModeBar": False, "responsive": True}
BUSINESS_UNITS = ["Port Operations", "Fleet and Workshop", "Power Generation", "Marine Services"]

CSS = f"""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:wght@400;500;600;700&display=swap');
html, body, [class*="css"], .stMarkdown, .stText, .stButton button, .stSelectbox, .stMultiSelect {{ font-family: 'Inter', sans-serif; }}
#MainMenu, footer, [data-testid="stToolbar"], [data-testid="stDecoration"], [data-testid="stStatusWidget"] {{ visibility: hidden; height: 0; }}
.block-container {{ padding-top: 1.6rem; padding-bottom: 3rem; max-width: 1400px; }}
h1, h2, h3 {{ color: {BRAND['ink']}; letter-spacing: -0.01em; }}
[data-testid="stSidebar"] {{ background: {BRAND['navy']}; }}
[data-testid="stSidebar"] * {{ color: #eef2f8 !important; }}
[data-testid="stSidebarNav"] a span {{ font-size: 0.92rem; }}
[data-testid="stSidebarNav"] a[aria-current="page"] {{ background: rgba(255,255,255,0.12); border-radius: 6px; }}
.ui-header {{ border-bottom: 1px solid {BRAND['grid']}; padding-bottom: 0.6rem; margin-bottom: 1.0rem; }}
.ui-eyebrow {{ font-size: 0.75rem; letter-spacing: 0.08em; text-transform: uppercase; color: {BRAND['ink_2']}; font-weight: 600; }}
.ui-title {{ font-size: 1.85rem; font-weight: 700; color: {BRAND['ink']}; margin: 0.1rem 0 0.2rem 0; }}
.ui-sub {{ color: {BRAND['ink_2']}; font-size: 0.98rem; }}
.ui-meta {{ color: {BRAND['ink_2']}; font-size: 0.8rem; margin-top: 0.35rem; }}
.ui-card {{ background: white; border: 1px solid {BRAND['grid']}; border-radius: 10px; padding: 0.9rem 1rem 0.7rem 1rem; height: 100%; }}
.ui-card.hero {{ border-left: 4px solid {BRAND['navy']}; }}
.ui-label {{ font-size: 0.78rem; color: {BRAND['ink_2']}; font-weight: 600; letter-spacing: 0.02em; min-height: 2.1em; }}
.ui-value {{ font-size: 1.65rem; font-weight: 700; color: {BRAND['ink']}; line-height: 1.2; margin-top: 0.15rem; }}
.ui-card.hero .ui-value {{ font-size: 2.2rem; }}
.ui-foot {{ font-size: 0.78rem; color: {BRAND['ink_2']}; margin-top: 0.25rem; }}
.ui-pill {{ display: inline-flex; align-items: center; gap: 0.35rem; font-size: 0.74rem; font-weight: 600; color: {BRAND['ink']};
             background: {BRAND['panel']}; border-radius: 999px; padding: 0.12rem 0.55rem; margin-top: 0.4rem; }}
.ui-dot {{ width: 0.55rem; height: 0.55rem; border-radius: 50%; display: inline-block; }}
.ui-insight {{ background: #eef4fc; border-left: 4px solid {SERIES[0]}; border-radius: 6px; padding: 0.75rem 1rem; color: {BRAND['ink']};
                font-size: 0.96rem; margin: 0.2rem 0 1rem 0; }}
.ui-note {{ font-size: 0.8rem; color: {BRAND['ink_2']}; }}
.ui-section {{ font-size: 1.08rem; font-weight: 650; color: {BRAND['ink']}; margin: 1.2rem 0 0.4rem 0; }}
div[data-testid="stMetricValue"] {{ font-weight: 700; }}
.stTabs [data-baseweb="tab-list"] {{ gap: 0.4rem; }}
.stTabs [data-baseweb="tab"] {{ font-weight: 600; }}
</style>
"""


def setup_page() -> None:
    st.markdown(CSS, unsafe_allow_html=True)


def header(eyebrow: str, title: str, subtitle: str) -> None:
    st.markdown(f"""<div class="ui-header"><div class="ui-eyebrow">{eyebrow}</div><div class="ui-title">{title}</div>
    <div class="ui-sub">{subtitle}</div><div class="ui-meta">Quayline Offshore Logistics (fictional data) | Data as of 31 December 2025</div></div>""",
                unsafe_allow_html=True)


def insight(text: str) -> None:
    st.markdown(f'<div class="ui-insight">{text}</div>', unsafe_allow_html=True)


def section(title: str) -> None:
    st.markdown(f'<div class="ui-section">{title}</div>', unsafe_allow_html=True)


def explain(how_to_read: str, methodology: str) -> None:
    c1, c2 = st.columns(2)
    with c1.expander("How to read this"):
        st.markdown(how_to_read)
    with c2.expander("Methodology"):
        st.markdown(methodology)


def status_pill(status: str) -> str:
    color = STATUS.get(status, BRAND["muted"])
    return f'<span class="ui-pill"><span class="ui-dot" style="background:{color}"></span>{status}</span>'


def fmt(value, unit: str) -> str:
    if value is None or (isinstance(value, float) and np.isnan(value)):
        return "n/a"
    if unit == "%":
        return f"{value:.1%}"
    if unit == "USD":
        return f"USD {value / 1e6:,.2f}M" if abs(value) >= 1e6 else f"USD {value / 1e3:,.0f}k"
    if unit == "days":
        return f"{value:,.0f} days"
    if unit == "ratio":
        return f"{value:.2f}"
    return f"{value:,.0f}"


def kpi_card(label: str, value, unit: str, target=None, status: str | None = None, delta=None, direction: str = "neutral",
             hero: bool = False) -> None:
    tgt = f"Target {fmt(target, unit)}" if target is not None and not (isinstance(target, float) and np.isnan(target)) else "No target"
    d = ""
    if delta is not None and not (isinstance(delta, float) and np.isnan(delta)) and abs(delta) < 1e-9:
        d = "No change vs previous period"
    elif delta is not None and not (isinstance(delta, float) and np.isnan(delta)):
        better = (delta < 0) if direction == "lower_is_better" else (delta > 0) if direction == "higher_is_better" else None
        word = "" if better is None else (" (better)" if better else " (worse)")
        if unit == "%":
            d = f"{delta * 100:+.1f} pts vs previous period{word}"
        else:
            d = f"{delta:+,.1f} vs previous period{word}" if unit in ("days", "ratio") else f"{fmt(abs(delta), unit) if unit == 'USD' else f'{abs(delta):,.0f}'} {'up' if delta >= 0 else 'down'} vs previous period{word}"
    pill = status_pill(status) if status else ""
    st.markdown(f"""<div class="ui-card{' hero' if hero else ''}"><div class="ui-label">{label}</div>
    <div class="ui-value">{fmt(value, unit)}</div><div class="ui-foot">{tgt}</div><div class="ui-foot">{d}</div>{pill}</div>""",
                unsafe_allow_html=True)


# ---------------------------------------------------------------- filters
def months() -> list[pd.Timestamp]:
    return list(pd.date_range("2022-01-01", "2025-12-01", freq="MS"))


def period_filter(key: str = "period") -> tuple[str, str, str, str, str]:
    """Returns (start, end, previous start, previous end, label)."""
    c1, c2 = st.columns([1, 2])
    grain = c1.selectbox("Period", ["Month", "Quarter", "Year"], index=0, key=f"{key}_grain")
    if grain == "Month":
        opts = months()[::-1]
        p = c2.selectbox("Month", opts, format_func=lambda d: d.strftime("%B %Y"), key=f"{key}_m")
        per = pd.Period(p, "M")
    elif grain == "Quarter":
        opts = sorted({pd.Period(m, "Q") for m in months()}, reverse=True)
        per = c2.selectbox("Quarter", opts, format_func=lambda q: f"Q{q.quarter} {q.year}", key=f"{key}_q")
    else:
        per = c2.selectbox("Year", [pd.Period(y, "Y") for y in [2025, 2024, 2023, 2022]], format_func=lambda y: str(y.year), key=f"{key}_y")
    prev = per - 1
    return (str(per.start_time.date()), str(per.end_time.date()), str(prev.start_time.date()), str(prev.end_time.date()),
            per.strftime("%B %Y") if grain == "Month" else (f"Q{per.quarter} {per.year}" if grain == "Quarter" else str(per.year)))


def scope_filter(key: str = "scope", origin: bool = True):
    from p2p.kpis.engine import Filters
    secs = sections()
    c = st.columns(3 if origin else 2)
    bus = c[0].multiselect("Business unit", BUSINESS_UNITS, key=f"{key}_bu", placeholder="All business units")
    sec_opts = secs[secs.business_unit.isin(bus)].section_name.tolist() if bus else secs.section_name.tolist()
    sel = c[1].multiselect("Section", sec_opts, key=f"{key}_sec", placeholder="All sections")
    org = c[2].multiselect("Supplier origin", ["Local", "Foreign"], key=f"{key}_org", placeholder="Local and foreign") if origin else []
    return Filters(business_units=bus, sections=sel, origins=org)


# ---------------------------------------------------------------- cached data
@st.cache_data(show_spinner=False)
def sections() -> pd.DataFrame:
    return query("select * from marts.dim_section order by section_id")


@st.cache_data(show_spinner=False)
def sql(q: str, params: tuple = ()) -> pd.DataFrame:
    return query(q, list(params))


@st.cache_data(show_spinner=False)
def artifact(name: str) -> pd.DataFrame:
    return pd.read_parquet(APP_DATA_DIR / f"{name}.parquet")


@st.cache_data(show_spinner=False)
def kpis(start: str, end: str, bus: tuple, secs: tuple, origins: tuple) -> pd.DataFrame:
    from p2p.kpis.engine import Filters, compute
    return compute(start, end, Filters(list(bus), list(secs), list(origins)))


def kpis_for(start, end, f) -> pd.DataFrame:
    return kpis(start, end, tuple(f.business_units), tuple(f.sections), tuple(f.origins))


# ---------------------------------------------------------------- charts
def shock_shapes(fig: go.Figure, x0=None, x1=None, labels: bool = True) -> go.Figure:
    for s in CFG.shocks:
        a, b = pd.Timestamp(s.start), pd.Timestamp(s.end)
        if s.name in ("Approval policy change", "New marine contract"):
            fig.add_vline(x=a, line_width=1, line_dash="dot", line_color=BRAND["muted"])
            if labels:
                fig.add_annotation(x=a, y=1.0, yref="paper", text=s.name, showarrow=False, xanchor="left", yanchor="top",
                                   font=dict(size=10, color=BRAND["ink_2"]))
        else:
            fig.add_vrect(x0=a, x1=b, fillcolor="#f0efec", opacity=0.8, layer="below", line_width=0)
            if labels:
                fig.add_annotation(x=a, y=1.0, yref="paper", text=s.name, showarrow=False, xanchor="left", yanchor="bottom",
                                   font=dict(size=10, color=BRAND["ink_2"]))
    if labels:  # the event labels use the space above the plot, so the legend goes below it
        fig.update_layout(legend=dict(orientation="h", yanchor="top", y=-0.14, xanchor="left", x=0), margin=dict(b=40))
    return fig


def fan_chart(hist: pd.DataFrame, fc: pd.DataFrame, title: str, y_title: str, hist_name: str = "Actual",
              color: str = SERIES[0]) -> go.Figure:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=hist.ds, y=hist.y, name=hist_name, line=dict(color=BRAND["ink"], width=2)))
    if "q0.025" in fc:
        fig.add_trace(go.Scatter(x=pd.concat([fc.ds, fc.ds[::-1]]), y=pd.concat([fc["q0.975"], fc["q0.025"][::-1]]), fill="toself",
                                 fillcolor="rgba(42,120,214,0.10)", line=dict(width=0), name="95% interval", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=pd.concat([fc.ds, fc.ds[::-1]]), y=pd.concat([fc["q0.9"], fc["q0.1"][::-1]]), fill="toself",
                             fillcolor="rgba(42,120,214,0.22)", line=dict(width=0), name="80% interval", hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=fc.ds, y=fc.yhat, name="Forecast", line=dict(color=color, width=2.5)))
    if title:
        st.caption(title)
    fig.update_layout(yaxis_title=y_title, height=380)
    return fig


def plot(fig: go.Figure) -> None:
    st.plotly_chart(fig, width="stretch", config=PLOT_CONFIG)


def footer() -> None:
    st.markdown("---")
    st.markdown('<div class="ui-note">Procurement Intelligence Platform. Portfolio project: all company names, people and figures are '
                'fictional and generated by a documented simulator. Source code, notebooks and methodology are on GitHub.</div>',
                unsafe_allow_html=True)


__all__ = ["ORIGIN_COLORS", "SERIES", "BRAND", "STATUS", "go", "np", "pd", "st"]
