import pytest

from conftest import requires_warehouse
from p2p.agent.agent import offline_answer
from p2p.agent.tools import search_policies


def test_policy_search_finds_threshold():
    r = search_policies("What is the MD approval threshold?")
    assert any("25,000" in p["text"] for p in r["passages"])


@requires_warehouse
@pytest.mark.parametrize("question, tool", [
    ("How are our procurement KPIs doing?", "get_kpis"),
    ("What is the demand forecast for Engine Room?", "forecast_demand"),
    ("Which critical lines should we expedite?", "at_risk_lines"),
    ("What if we approve purchase orders twice as fast?", "run_scenario"),
    ("Which model should we trust for cash?", "recommend_model"),
])
def test_offline_routing(question, tool):
    r = offline_answer(question)
    assert tool in [s.tool for s in r.steps]
    assert not any(s.error for s in r.steps)
