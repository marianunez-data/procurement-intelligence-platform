import json

from ui import BRAND, explain, footer, header, insight, pd, section, st
from p2p.agent.agent import ProcurementAgent
from p2p.config import APP_DATA_DIR

header("Assistant", "Procurement Agent", "Ask questions in plain language. The agent answers with governed data, forecasts, simulations and company policies, and shows its work.")

agent = ProcurementAgent()
mode = "Live language model: " + agent.cfg["model"] if agent.mode == "live" else "Offline demo mode"
c1, c2 = st.columns([2, 1])
c1.markdown(f"**Mode:** {mode}")
if agent.mode == "offline":
    c1.caption("Without an API key the agent routes questions with transparent rules to the same tools. Add GROQ_API_KEY or GEMINI_API_KEY "
               "in the app secrets for free-form questions.")
with c2:
    if (APP_DATA_DIR / "evals_report.json").exists():
        ev = json.loads((APP_DATA_DIR / "evals_report.json").read_text())
        st.markdown(f"**Evaluation suite:** {ev['pass_rate']:.0%} of {ev['cases']} cases passed "
                    f"(tool choice {ev['tool_selection_accuracy']:.0%}, guardrails {ev['guardrail_pass_rate']:.0%}, {ev['mode']} mode, {ev['run_at']}).")

SUGGESTED = [
    "How are our procurement KPIs doing in December 2025?",
    "Which critical lines in Engine Room should we expedite?",
    "What if we approve purchase orders twice as fast?",
    "How much cash will we pay out in the next weeks?",
    "What is the approval threshold for the Managing Director?",
    "Which model should we trust for the cash-out forecast?",
    "Why is the forecast for Tugboats what it is?",
    "Why did OTIF drop?",
]
section("Suggested questions")
cols = st.columns(2)
for i, q in enumerate(SUGGESTED):
    if cols[i % 2].button(q, key=f"sq{i}", width="stretch"):
        st.session_state["pending"] = q

if "chat" not in st.session_state:
    st.session_state.chat = []

for m in st.session_state.chat:
    with st.chat_message(m["role"], avatar=":material/person:" if m["role"] == "user" else ":material/insights:"):
        st.markdown(m["content"])
        if m.get("trace"):
            with st.expander(f"How this answer was produced ({len(m['trace'])} tool call(s), {m['seconds']:.1f} s)"):
                for i, s in enumerate(m["trace"], 1):
                    st.markdown(f"**{i}. `{s['tool']}`** with arguments `{json.dumps(s['args'])}` ({s['seconds']:.2f} s)")
                    if "sql" in s["result"]:
                        st.code(s["result"]["sql"], language="sql")
                    if s.get("error"):
                        st.error(s["error"])

prompt = st.chat_input("Ask about backlog, suppliers, lead times, KPIs, forecasts, cash, scenarios or policies")
prompt = prompt or st.session_state.pop("pending", None)
if prompt:
    st.session_state.chat.append({"role": "user", "content": prompt})
    with st.spinner("Analysing..."):
        history = [{"role": m["role"], "content": m["content"]} for m in st.session_state.chat[:-1]]
        r = agent.ask(prompt, history)
    st.session_state.chat.append({"role": "assistant", "content": r.answer, "seconds": r.seconds,
                                  "trace": [{"tool": s.tool, "args": s.args, "result": s.result if isinstance(s.result, dict) else {},
                                             "seconds": s.seconds, "error": s.error} for s in r.steps]})
    st.rerun()

if st.session_state.chat and st.button("Clear conversation"):
    st.session_state.chat = []
    st.rerun()

explain(
    "Type a question or click a suggestion. Each answer can be expanded to see which tools were used, with which arguments, and the SQL "
    "behind any number. The agent can draft messages for you to review but never sends anything.",
    "Tool-calling agent with 13 read-only tools (KPIs, KPI change analysis, SQL on the warehouse, demand forecast, backlog and cash "
    "forecast, SHAP explanations, model recommendation, arrival dates, at-risk lines, Monte Carlo scenarios, policy search, email drafts). "
    "Guardrails: read-only SQL validation, domain scope, prompt-injection refusal. The same tools are exposed through an MCP server. "
    "An evaluation suite of 30 cases runs in CI.")
footer()
