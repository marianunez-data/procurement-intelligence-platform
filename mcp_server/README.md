# MCP server

Exposes the procurement agent's tools through the Model Context Protocol, so any MCP client (Claude Desktop, IDE assistants, other agents)
can query Quayline's KPIs, forecasts, arrival dates, scenarios and policies.

```bash
pip install -r requirements.txt && pip install -e .
python mcp_server/server.py
```

Claude Desktop (`claude_desktop_config.json`):

```json
{"mcpServers": {"p2p": {"command": "python", "args": ["/absolute/path/procurement-intelligence-platform/mcp_server/server.py"]}}}
```

Tools: `get_kpis`, `explain_kpi_change`, `query_warehouse`, `describe_schema`, `forecast_demand`, `forecast_backlog_and_cash`,
`explain_forecast`, `lead_time_for`, `at_risk_lines`, `run_scenario`, `search_policies`, `recommend_model`, `draft_email`. All read-only.
