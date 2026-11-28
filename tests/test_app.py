import pytest
from streamlit.testing.v1 import AppTest

from conftest import ROOT, requires_warehouse

PAGES = ["cockpit", "backlog", "suppliers", "spend_cash", "forecast_arena", "scenario_planner", "lead_time", "sql_explorer",
         "data_quality", "agent", "about"]


@pytest.mark.parametrize("page", PAGES)
def test_page_renders_without_errors(page):
    at = AppTest.from_file(str(ROOT / "app" / "pages" / f"{page}.py"), default_timeout=300)
    at.run()
    assert not at.exception, [e.value for e in at.exception]
