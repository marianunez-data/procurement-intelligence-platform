import asyncio
import sys

from conftest import ROOT

sys.path.insert(0, str(ROOT / "mcp_server"))


def test_mcp_server_exposes_all_tools():
    import server
    tools = asyncio.run(server.mcp.list_tools())
    names = {t.name for t in tools}
    assert {"get_kpis", "run_scenario", "lead_time_for", "search_policies", "query_warehouse"} <= names
    assert len(names) == 13
