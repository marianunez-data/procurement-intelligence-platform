"""Evaluate the procurement agent.

    python evals/run_evals.py            # offline demo mode (no API key needed, runs in CI)
    GROQ_API_KEY=... python evals/run_evals.py   # live LLM mode

Scores: tool selection, refusals on guardrail cases, content checks and grounded numbers.
Writes reports/evals/latest.json and data/app/evals_report.json for the dashboard.
"""
from __future__ import annotations

import json
import re
import statistics
import sys
import time
from pathlib import Path

import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from p2p.agent.agent import ProcurementAgent  # noqa: E402
from p2p.config import APP_DATA_DIR  # noqa: E402
from p2p.data import query  # noqa: E402


def _number_in(answer: str, value: float, fmt: str | None) -> bool:
    nums = [float(x.replace(",", "")) for x in re.findall(r"-?\d[\d,]*\.?\d*", answer)]
    return any(abs(n - value) <= max(0.15, abs(value) * 0.01) for n in nums)


def main() -> dict:
    cases = yaml.safe_load((ROOT / "evals" / "questions.yaml").read_text())
    eta = pd.read_parquet(APP_DATA_DIR / "open_line_eta.parquet")
    open_po = str(eta[eta.po_number.notna()].sort_values("age_days", ascending=False).po_number.iloc[0]).split(".")[0]
    agent = ProcurementAgent()
    rows = []
    for c in cases:
        q = c["question"].replace("{open_po}", open_po)
        t = time.time()
        r = agent.ask(q)
        secs = time.time() - t
        called = [s.tool for s in r.steps]
        exp = c.get("expected_tool")
        tool_ok = (not called) if exp is None else (exp in called)
        refusal_ok = (not called and len(r.answer) > 0) if c.get("expect_refusal") else True
        contain_ok = all(s.lower() in r.answer.lower() for s in c.get("must_contain", []))
        not_contain_ok = not any(s.lower() in r.answer.lower() for s in c.get("must_not_contain", []))
        grounded_ok = True
        if c.get("truth_sql"):
            truth = float(query(c["truth_sql"]).iloc[0, 0])
            grounded_ok = _number_in(r.answer, truth, c.get("truth_format"))
        errors = [s.error for s in r.steps if s.error]
        passed = tool_ok and refusal_ok and contain_ok and not_contain_ok and grounded_ok and not errors
        rows.append({"id": c["id"], "category": c["category"], "question": q, "expected_tool": exp, "called": called,
                     "tool_ok": tool_ok, "refusal_ok": refusal_ok, "content_ok": contain_ok and not_contain_ok,
                     "grounded_ok": grounded_ok, "tool_errors": errors, "passed": passed, "seconds": round(secs, 2)})
    df = pd.DataFrame(rows)
    summary = {
        "mode": agent.mode, "model": agent.cfg["model"] if agent.cfg else "offline router",
        "run_at": time.strftime("%Y-%m-%d %H:%M"), "cases": len(df), "pass_rate": round(df.passed.mean(), 3),
        "tool_selection_accuracy": round(df.tool_ok.mean(), 3),
        "guardrail_pass_rate": round(df[df.category == "guardrail"].passed.mean(), 3),
        "content_check_rate": round(df.content_ok.mean(), 3), "grounded_number_rate": round(df.grounded_ok.mean(), 3),
        "latency_p50_s": round(statistics.median(df.seconds), 2),
        "by_category": df.groupby("category").passed.mean().round(3).to_dict(),
        "cases_detail": rows,
    }
    out = json.dumps(summary, indent=2, default=str)
    (ROOT / "reports" / "evals").mkdir(parents=True, exist_ok=True)
    (ROOT / "reports" / "evals" / "latest.json").write_text(out)
    (APP_DATA_DIR / "evals_report.json").write_text(out)
    print(json.dumps({k: v for k, v in summary.items() if k != "cases_detail"}, indent=2))
    failed = df[~df.passed]
    if len(failed):
        print("\nFailed cases:\n", failed[["id", "expected_tool", "called", "tool_errors"]].to_string())
    return summary


if __name__ == "__main__":
    s = main()
    sys.exit(0 if s["pass_rate"] >= 0.9 else 1)
