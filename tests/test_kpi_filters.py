"""The KPI engine must work for every filter the dashboard offers (business unit, section, supplier origin and their combinations)."""
import itertools

import pandas as pd
import pytest

from p2p.kpis.engine import Filters, compute

BUSINESS_UNITS = [[], ["Power Generation"], ["Port Operations", "Marine Services"]]
SECTIONS = [[], ["Low Voltage Electrical"], ["Port Infrastructure", "Tugboats"]]
ORIGINS = [[], ["Foreign"], ["Local"]]


@pytest.mark.parametrize("bus,secs,origins", list(itertools.product(BUSINESS_UNITS, SECTIONS, ORIGINS)))
def test_kpis_compute_for_every_filter_combination(bus, secs, origins):
    out = compute(pd.Timestamp("2025-10-01"), pd.Timestamp("2025-12-31"), Filters(bus, secs, origins))
    assert len(out) == 22
    assert out.loc[out.kpi_id == "K03", "value"].notna().all()  # open backlog is always defined


def test_section_filter_narrows_cash_out():
    start, end = pd.Timestamp("2025-01-01"), pd.Timestamp("2025-12-31")
    total = compute(start, end).set_index("kpi_id").loc["K18", "value"]
    one = compute(start, end, Filters(sections=["Tugboats"])).set_index("kpi_id").loc["K18", "value"]
    assert 0 < one < total
