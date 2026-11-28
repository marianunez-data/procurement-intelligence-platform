"""The Quayline procurement agent: a tool-calling loop with tracing and an offline demo mode.

Live mode uses any OpenAI-compatible chat API with tool calling. Configure one of:

    GROQ_API_KEY       (free tier, default model set by P2P_LLM_MODEL)
    GEMINI_API_KEY     (free tier through the OpenAI-compatible endpoint)
    OPENAI_API_KEY
    P2P_LLM_BASE_URL + P2P_LLM_API_KEY (any other compatible provider)

Without a key the agent runs in offline demo mode: a transparent rule-based router calls the same
tools and formats the answer, so the dashboard and the evaluation suite always work.
"""
from __future__ import annotations

import json
import os
import re
import time
from dataclasses import dataclass, field

from p2p.agent import tools as T
from p2p.agent.guardrails import GuardrailError, check_request

SYSTEM_PROMPT = """You are the procurement analytics assistant of Quayline Offshore Logistics (a fictional company).
You answer questions from managers, buyers and planners about requisitions, purchase orders, suppliers, lead times,
backlog, KPIs, forecasts, cash out, scenarios and procurement policies.

Rules:
- Use the tools to get every number. Never invent figures. If the tools cannot answer, say so.
- Prefer the specialised tools (get_kpis, forecast_demand, lead_time_for, at_risk_lines, run_scenario, search_policies)
  and use query_warehouse only when no specialised tool fits. Call describe_schema before writing SQL.
- Quote policies with their document name when you use search_policies.
- You can draft emails with draft_email, but you never send anything.
- Write in a formal, concise business tone. No emojis. Use short paragraphs or a compact table.
- State units (days, lines, USD) and the period for every number. Give ranges (P10 to P90) for forecasts.
- End with one recommended next action when it helps the user decide.
- The data covers January 2022 to 31 December 2025 (extraction date)."""


@dataclass
class Step:
    tool: str
    args: dict
    result: dict
    seconds: float
    error: str | None = None


@dataclass
class AgentResponse:
    answer: str
    steps: list[Step] = field(default_factory=list)
    mode: str = "offline"
    model: str | None = None
    seconds: float = 0.0


def llm_config() -> dict | None:
    if os.getenv("GROQ_API_KEY"):
        return {"base_url": "https://api.groq.com/openai/v1", "api_key": os.environ["GROQ_API_KEY"],
                "model": os.getenv("P2P_LLM_MODEL", "llama-3.3-70b-versatile")}
    if os.getenv("GEMINI_API_KEY"):
        return {"base_url": "https://generativelanguage.googleapis.com/v1beta/openai/", "api_key": os.environ["GEMINI_API_KEY"],
                "model": os.getenv("P2P_LLM_MODEL", "gemini-2.0-flash")}
    if os.getenv("OPENAI_API_KEY"):
        return {"base_url": None, "api_key": os.environ["OPENAI_API_KEY"], "model": os.getenv("P2P_LLM_MODEL", "gpt-4o-mini")}
    if os.getenv("P2P_LLM_BASE_URL") and os.getenv("P2P_LLM_API_KEY"):
        return {"base_url": os.environ["P2P_LLM_BASE_URL"], "api_key": os.environ["P2P_LLM_API_KEY"],
                "model": os.environ.get("P2P_LLM_MODEL", "default")}
    return None


def _run_tool(name: str, args: dict) -> Step:
    t = time.time()
    try:
        res = T.call_tool(name, args)
        return Step(name, args, res, time.time() - t)
    except (GuardrailError, ValueError, KeyError, TypeError) as e:
        return Step(name, args, {"error": str(e)}, time.time() - t, error=str(e))


class ProcurementAgent:
    def __init__(self, max_steps: int = 6):
        self.cfg = llm_config()
        self.max_steps = max_steps

    @property
    def mode(self) -> str:
        return "live" if self.cfg else "offline"

    def ask(self, question: str, history: list[dict] | None = None) -> AgentResponse:
        t0 = time.time()
        refusal = check_request(question)
        if refusal:
            return AgentResponse(refusal, [], self.mode, self.cfg["model"] if self.cfg else None, time.time() - t0)
        resp = self._live(question, history or []) if self.cfg else offline_answer(question)
        resp.seconds = time.time() - t0
        return resp

    def _live(self, question: str, history: list[dict]) -> AgentResponse:
        from openai import OpenAI
        client = OpenAI(api_key=self.cfg["api_key"], base_url=self.cfg["base_url"]) if self.cfg["base_url"] else OpenAI(api_key=self.cfg["api_key"])
        msgs = [{"role": "system", "content": SYSTEM_PROMPT}, *history[-6:], {"role": "user", "content": question}]
        steps: list[Step] = []
        for _ in range(self.max_steps):
            r = client.chat.completions.create(model=self.cfg["model"], messages=msgs, tools=T.openai_tool_specs(),
                                               tool_choice="auto", temperature=0.1)
            m = r.choices[0].message
            if not m.tool_calls:
                return AgentResponse(m.content or "", steps, "live", self.cfg["model"])
            msgs.append({"role": "assistant", "content": m.content or "", "tool_calls": [tc.model_dump() for tc in m.tool_calls]})
            for tc in m.tool_calls:
                args = json.loads(tc.function.arguments or "{}")
                st = _run_tool(tc.function.name, args)
                steps.append(st)
                msgs.append({"role": "tool", "tool_call_id": tc.id, "content": json.dumps(st.result, default=str)[:12000]})
        return AgentResponse("I could not complete the analysis within the step limit. Please narrow the question.", steps, "live", self.cfg["model"])


# ---------------------------------------------------------------- offline demo mode
SECTION_WORDS = ["cranes and lifting", "reach stackers", "port infrastructure", "light vehicles", "heavy duty trucks", "minor equipment",
                 "generators", "low voltage electrical", "hv switchgear", "tugboats", "engine room", "deck and safety"]


def _find_section(q: str) -> str | None:
    ql = q.lower()
    for s in SECTION_WORDS:
        if s in ql or s.rstrip("s") in ql:
            return s.title().replace("Hv", "HV").replace("And", "and")
    return None


def _fmt_num(x, unit=""):
    if x is None:
        return "n/a"
    if unit == "%":
        return f"{x:.1%}"
    if unit == "USD":
        return f"USD {x:,.0f}"
    return f"{x:,.1f}" if isinstance(x, float) and abs(x) < 100 else f"{x:,.0f}"


def offline_answer(q: str) -> AgentResponse:
    """Rule-based routing used when no LLM key is configured. Same tools, templated wording."""
    ql = q.lower()
    steps: list[Step] = []
    sec = _find_section(q)

    def use(name, **args):
        st = _run_tool(name, args)
        steps.append(st)
        return st.result

    if re.search(r"po\s*#?\s*(45\d{8})", ql) or re.search(r"\b(45\d{8})\b", ql):
        po = re.search(r"(45\d{8})", ql).group(1)
        r = use("lead_time_for", po_number=po)
        if "error" in r:
            return AgentResponse(r["error"], steps)
        rows = r["lines"]
        lines = [f"- Line {x['pr_line_key']} ({x['supplier_name']}, {x['supplier_origin']}): status {x['lifecycle_status']}, "
                 f"open for {x['age_days']} days. Expected arrival {x['eta_p50']} (P50), latest likely {x['eta_p90']} (P90)."
                 for x in rows]
        risk = max(x["risk_over_150_days"] for x in rows)
        return AgentResponse(f"PO {po} has {len(rows)} open line(s):\n" + "\n".join(lines) +
                             f"\n\nProbability that a line exceeds 150 days from requisition: {risk:.0%}. "
                             "Recommended action: if the equipment is critical, expedite according to PRC-SOP-014.", steps)
    if any(w in ql for w in ["what if", "scenario", "simulate", "if we", "faster approval", "approve faster", "pay faster", "local suppliers"]):
        args = {}
        if "approv" in ql:
            args["approval_time"] = 0.5
        if "downpayment" in ql or "pay faster" in ql or "finance" in ql:
            args["downpayment_time"] = 0.5
        if "local" in ql:
            args["local_share_change"] = 0.10
        if "demand" in ql and ("increase" in ql or "more" in ql or "%" in ql):
            m = re.search(r"(\d+)\s*%", ql)
            args["demand_change"] = int(m.group(1)) / 100 if m else 0.15
        if not args:
            args = {"approval_time": 0.5, "downpayment_time": 0.5}
        r = use("run_scenario", **args)
        b, s, d = r["baseline"], r["scenario"], r["difference"]
        return AgentResponse(
            f"Scenario simulated from {r['as_of']} over 12 weeks (Monte Carlo, levers: {', '.join(f'{k}={v}' for k, v in args.items())}).\n\n"
            f"| Measure | Baseline | Scenario | Difference |\n|---|---|---|---|\n"
            f"| Open backlog in week 12 (P50, lines) | {b['open_lines_week12_p50']:,.0f} | {s['open_lines_week12_p50']:,.0f} | {d['open_lines_week12_p50']:+,.0f} |\n"
            f"| Lines received in 12 weeks | {b['receipts_12w_mean']:,.0f} | {s['receipts_12w_mean']:,.0f} | {d['receipts_12w_mean']:+,.0f} |\n"
            f"| Cash out in 12 weeks (USD) | {b['cash_out_12w_mean_usd']:,.0f} | {s['cash_out_12w_mean_usd']:,.0f} | {d['cash_out_12w_mean_usd']:+,.0f} |\n\n"
            "Faster internal steps bring deliveries and payments forward: the backlog falls and cash goes out earlier.", steps)
    if any(w in ql for w in ["policy", "procedure", "rule", "threshold", "allowed", "approve", "approval limit", "delegation", "sop"]):
        r = use("search_policies", question=q)
        if not r["passages"]:
            return AgentResponse("I did not find a policy passage on that topic.", steps)
        parts = []
        for p in r["passages"][:2]:
            excerpt = re.sub(r"\s+", " ", p["text"])[:650]
            parts.append(f"According to **{p['document']}** ({p['source']}):\n\n{excerpt}")
        return AgentResponse("\n\n".join(parts), steps)
    if any(w in ql for w in ["at risk", "risk", "expedite", "late", "overdue", "oldest", "stuck"]):
        r = use("at_risk_lines", section=sec, top=8, critical_only="critical" in ql)
        rows = r["lines"]
        txt = "\n".join(f"| {x['pr_line_key']} | {x['section_name']} | {x['supplier_origin']} | {x['lifecycle_status']} | {x['age_days']} | {x['eta_p50']} | {x['risk_over_150_days']:.0%} |" for x in rows)
        return AgentResponse(f"Open lines with the highest risk of exceeding 150 days{(' in ' + sec) if sec else ''} "
                             f"({r['count_open']} open lines in scope):\n\n| Line | Section | Origin | Status | Age (days) | ETA P50 | Risk >150 d |\n|---|---|---|---|---|---|---|\n{txt}\n\n"
                             "Recommended action: expedite the critical lines first and re-source lines stuck at RFQ stage.", steps)
    if "why" in ql and "forecast" in ql and sec:
        r = use("explain_forecast", section=sec)
        drivers = "\n".join(f"- {d['feature']}: {d['effect_pct']:+.0%}" for d in r["drivers"])
        return AgentResponse(f"The 4-weeks-ahead forecast for {sec} is {r['forecast_lines']} lines against a typical {r['baseline_lines']} "
                             f"lines. The main drivers (SHAP) are:\n{drivers}", steps)
    if any(w in ql for w in ["which model", "trust", "recommend", "best model"]):
        r = use("recommend_model", use_case=q)
        return AgentResponse(f"**{r['use_case']}**: use **{r['recommended']}**. {r['why']}\n\nEvidence: {r['evidence']}", steps)
    if any(w in ql for w in ["backlog", "cash", "payment"]) and any(w in ql for w in ["forecast", "next", "will", "expect", "predict"]):
        r = use("forecast_backlog_and_cash")
        ob, co = r["forecast"]["open_lines"], r["forecast"]["cash_out"]
        return AgentResponse(
            f"Monte Carlo forecast from the extraction date:\n\n"
            f"- Open backlog in 12 weeks: about {ob[-1]['yhat']:,.0f} lines (80% range {ob[-1]['q0.1']:,.0f} to {ob[-1]['q0.9']:,.0f}).\n"
            f"- Cash out over the next 12 weeks: about USD {sum(x['yhat'] for x in co):,.0f}; next 4 weeks USD {sum(x['yhat'] for x in co[:4]):,.0f}.", steps)
    if any(w in ql for w in ["forecast", "next weeks", "next quarter", "demand", "how many requisition", "how many lines"]):
        r = use("forecast_demand", section=sec)
        w = r["weekly"]
        return AgentResponse(f"Forecast of requisition lines for {sec or 'the company'} ({r['model']}):\n\n"
                             f"- Next 4 weeks: {r['next_4_weeks_total']:,.0f} lines\n- Next 12 weeks: {r['next_12_weeks_total']:,.0f} lines\n"
                             f"- Week of {w[0]['ds']}: {w[0]['yhat']:.0f} lines (80% range {w[0]['q0.1']:.0f} to {w[0]['q0.9']:.0f})", steps)
    if any(w in ql for w in ["why", "change", "drop", "increase", "fell", "rose", "worse", "better"]):
        kid = _guess_kpi(ql)
        r = use("explain_kpi_change", kpi_id=kid, month="2025-12-01")
        u = r.get("unit", "")
        def fv(v):
            return _fmt_num(v, "%" if u == "%" else ("USD" if u == "USD" else ""))
        def fc(v):
            if v is None:
                return "n/a"
            return f"{v * 100:+.1f} pts" if u == "%" else f"{v:+,.1f}"
        br = "\n".join(f"| {x['segment']} | {fv(x['previous'])} | {fv(x['current'])} | {fc(x['change'])} |" for x in r["breakdown"])
        moves = [x for x in r["breakdown"] if x["change"] is not None]
        worst = min(moves, key=lambda x: x["change"] * (1 if r.get("direction") == "higher_is_better" else -1)) if moves else None
        lead = (f" The largest deterioration came from **{worst['segment']}** ({fc(worst['change'])})." if worst else "")
        return AgentResponse(f"{r['kpi_name']} ({kid}) moved from {fv(r['company']['previous'])} in November to "
                             f"{fv(r['company']['current'])} in December 2025.{lead}\n\n| Segment | November | December | Change |\n|---|---|---|---|\n{br}", steps)
    if any(w in ql for w in ["kpi", "otif", "cycle time", "performance", "how are we doing", "status"]):
        r = use("get_kpis", period_start="2025-12-01", period_end="2025-12-31")
        k = r["kpis"]
        off = [x for x in k if x["status"] == "Off target"]
        rows = "\n".join(f"| {x['kpi_name']} | {_fmt_num(x['value'], x['unit'] if x['unit'] in ('%', 'USD') else '')} | {x['status']} |" for x in k if x["value"] is not None)
        return AgentResponse(f"Procurement KPIs for December 2025 ({len(off)} off target):\n\n| KPI | Value | Status |\n|---|---|---|\n{rows}", steps)
    r = use("describe_schema")
    return AgentResponse("Offline demo mode answers a fixed set of question types: KPIs, KPI changes, demand, backlog and cash forecasts, "
                         "PO arrival dates, at-risk lines, what-if scenarios, model choice and policies. Add an API key for free-form "
                         "questions (the live agent can write SQL on the tables listed in the trace).", steps)


def _guess_kpi(ql: str) -> str:
    table = [("otif", "K11"), ("cycle", "K01"), ("backlog value", "K04"), ("backlog", "K03"), ("critical", "K02"), ("cash", "K18"),
             ("lead time", "K10"), ("downpayment", "K17"), ("approval", "K09"), ("local", "K14"), ("rejection", "K13"), ("work order", "K20")]
    for w, k in table:
        if w in ql:
            return k
    return "K03"
