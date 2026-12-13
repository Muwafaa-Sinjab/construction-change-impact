"""
Tests for the cost engine (SCRUM-10).
The expected numbers are hand-calculated from the sample project.
"""

import pytest

from core.engines.cost import compute_costs, delay_cost
from core.models import load_sample


@pytest.fixture
def snapshot():
    """Load a fresh copy of the sample project for every test."""
    return load_sample()


def test_bac_is_exactly_10_million(snapshot):
    """The sum of all activity costs is exactly 10,000,000."""
    result = compute_costs(snapshot)
    assert result["bac"] == 10_000_000


def test_activity_totals(snapshot):
    """Check the cost of 4 known activities."""
    activities = compute_costs(snapshot)["activities"]
    assert activities["A1"]["total"] == 218_000
    assert activities["A3"]["total"] == 1_307_000
    assert activities["A13"]["total"] == 143_400
    assert activities["A15"]["total"] == 68_000


def test_activity_cost_breakdown(snapshot):
    """A1: labour and equipment 162,000 + material 56,000 = 218,000."""
    a1 = compute_costs(snapshot)["activities"]["A1"]
    assert a1["labour_equipment"] == 162_000
    assert a1["material"] == 56_000


def test_activity_total_is_sum_of_parts(snapshot):
    """For every activity: total = labour and equipment + material."""
    activities = compute_costs(snapshot)["activities"]
    for values in activities.values():
        assert values["total"] == values["labour_equipment"] + values["material"]


def test_bac_is_sum_of_activities(snapshot):
    """BAC = sum of the activity totals."""
    result = compute_costs(snapshot)
    total = sum(a["total"] for a in result["activities"].values())
    assert result["bac"] == total


def test_compute_costs_does_not_change_snapshot(snapshot):
    """The engine only reads the snapshot, it never modifies it."""
    before = load_sample()
    compute_costs(snapshot)
    assert snapshot == before


def test_unknown_resource_raises_error(snapshot):
    """An unknown resource id raises a ValueError."""
    snapshot["activities"][0]["assignments"][0]["resource_id"] = "R99"
    with pytest.raises(ValueError):
        compute_costs(snapshot)


def test_delay_cost_with_delay():
    """3 days of delay x 4000 = 12,000."""
    assert delay_cost(223, 226, 4000) == 12_000


def test_delay_cost_without_delay():
    """Same finish day means no delay cost."""
    assert delay_cost(223, 223, 4000) == 0


def test_delay_cost_when_finishing_earlier():
    """Finishing earlier never gives a negative cost, it gives 0."""
    assert delay_cost(223, 220, 4000) == 0