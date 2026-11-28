"""MCP server exposing the Quayline procurement tools to any MCP client (Claude Desktop, IDEs, other agents).

Run locally:
    python mcp_server/server.py                 # stdio transport

Claude Desktop configuration (claude_desktop_config.json):
    {"mcpServers": {"p2p": {"command": "python", "args": ["/path/to/repo/mcp_server/server.py"]}}}

All tools are read-only. `draft_email` returns a draft and never sends anything.
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

try:  # MCP Python SDK 2.x
    from mcp.server.mcpserver import MCPServer as Server  # noqa: E402
except ImportError:  # SDK 1.x
    from mcp.server.fastmcp import FastMCP as Server  # noqa: E402

from p2p.agent import tools as T  # noqa: E402

mcp = Server("procurement-intelligence", instructions=(
    "Read-only procurement analytics for Quayline Offshore Logistics (fictional data, 2022-2025): KPIs, backlog, "
    "supplier lead times, forecasts, Monte Carlo scenarios and procurement policies."))


@mcp.tool()
def get_kpis(period_start: str = "2025-12-01", period_end: str = "2025-12-31", business_unit: str | None = None,
             supplier_origin: str | None = None) -> dict:
    """Governed procurement KPIs (value, target, status) for a period, optionally filtered."""
    return T.get_kpis(period_start, period_end, business_unit, supplier_origin)


@mcp.tool()
def explain_kpi_change(kpi_id: str, month: str = "2025-12-01") -> dict:
    """Month-on-month change of a KPI (K01..K22) broken down by business unit and supplier origin."""
    return T.explain_kpi_change(kpi_id, month)


@mcp.tool()
def query_warehouse(sql: str) -> dict:
    """Run one read-only SELECT on schemas marts, kpis or reference (max 200 rows)."""
    return T.query_warehouse(sql)


@mcp.tool()
def describe_schema() -> dict:
    """List analytical tables and columns."""
    return T.describe_schema()


@mcp.tool()
def forecast_demand(section: str | None = None) -> dict:
    """12-week forecast of requisition lines for a section or the whole company."""
    return T.forecast_demand(section)


@mcp.tool()
def forecast_backlog_and_cash() -> dict:
    """Monte Carlo forecast of open backlog and weekly cash out for 12 weeks."""
    return T.forecast_backlog_and_cash()


@mcp.tool()
def explain_forecast(section: str) -> dict:
    """SHAP drivers behind a section's 4-weeks-ahead forecast."""
    return T.explain_forecast(section)


@mcp.tool()
def lead_time_for(po_number: str | None = None, pr_line_key: str | None = None) -> dict:
    """Predicted arrival dates (P50, P90) and ageing risk for an open PO or requisition line."""
    return T.lead_time_for(po_number, pr_line_key)


@mcp.tool()
def at_risk_lines(section: str | None = None, top: int = 10, critical_only: bool = False) -> dict:
    """Open lines most at risk of exceeding 150 days."""
    return T.at_risk_lines(section, top, critical_only)


@mcp.tool()
def run_scenario(approval_time: float = 1.0, downpayment_time: float = 1.0, buyer_speed: float = 1.0,
                 foreign_lead_time: float = 1.0, local_share_change: float = 0.0, demand_change: float = 0.0,
                 extra_downpayment_days_foreign: float = 0.0) -> dict:
    """Monte Carlo what-if over 12 weeks against the baseline."""
    return T.run_scenario(approval_time, downpayment_time, buyer_speed, foreign_lead_time, local_share_change,
                          demand_change, extra_downpayment_days_foreign)


@mcp.tool()
def search_policies(question: str) -> dict:
    """Search procurement policies and procedures (returns passages with source documents)."""
    return T.search_policies(question)


@mcp.tool()
def recommend_model(use_case: str) -> dict:
    """Which forecasting approach to trust for a planning use case, with backtest evidence."""
    return T.recommend_model(use_case)


@mcp.tool()
def draft_email(recipient_role: str, subject: str, key_points: list[str]) -> dict:
    """Draft (never send) an email for a person to review."""
    return T.draft_email(recipient_role, subject, key_points)


if __name__ == "__main__":
    mcp.run()
