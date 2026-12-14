"""
Tests for the finance engine (SCRUM-11).
The expected numbers are hand-checked on the sample project.
"""

import copy

import pytest

from core.engines.finance import compute_finance
from core.models import load_sample


@pytest.fixture
def cash_flow():
    """Cash flow of the sample project (years 1-5)."""
    return load_sample()["cash_flow"]


def test_main_indicators(cash_flow):
    """Development 10,000,000 and r = 10%: NPV, ROI, B/C and payback."""
    result = compute_finance(10_000_000, cash_flow, 0.10)
    assert result["npv"] == pytest.approx(614_202.95, abs=0.01)
    assert result["roi"] == pytest.approx(0.0571, abs=0.0001)
    assert result["bc_ratio"] == pytest.approx(1.0571, abs=0.0001)
    assert result["payback"] == pytest.approx(4.6467, abs=0.0001)
    assert result["payback_text"] == "4.65 years"
    assert result["payback_warning"] is None
    assert result["feasible"] is True


def test_yearly_differences(cash_flow):
    """The table has years 0..5 and the expected yearly differences."""
    table = compute_finance(10_000_000, cash_flow, 0.10)["table"]
    assert [row["year"] for row in table] == [0, 1, 2, 3, 4, 5]
    expected = [-10_000_000, 2_545_454.55, 2_314_049.59,
                2_103_681.44, 1_912_437.68, 1_738_579.70]
    for row, value in zip(table, expected):
        assert row["difference"] == pytest.approx(value, abs=0.01)


def test_cumulative_after_year_4(cash_flow):
    """Cumulative position after year 4 is still negative."""
    table = compute_finance(10_000_000, cash_flow, 0.10)["table"]
    assert table[4]["cumulative"] == pytest.approx(-1_124_376.75, abs=0.01)


def test_npv_is_sum_of_differences(cash_flow):
    """NPV = sum of all yearly differences (investment counted once)."""
    result = compute_finance(10_000_000, cash_flow, 0.10)
    total = sum(row["difference"] for row in result["table"])
    assert result["npv"] == pytest.approx(total)


# ---- The 4 payback cases ----------------------------------------------

def test_payback_a_no_investment(cash_flow):
    """(a) No investment: payback is 0."""
    result = compute_finance(0, cash_flow, 0.10)
    assert result["payback"] == 0
    assert result["payback_warning"] is None


def test_payback_b_normal_crossing(cash_flow):
    """(b) Normal case: the position turns positive during year 5."""
    result = compute_finance(10_000_000, cash_flow, 0.10)
    assert result["payback"] == pytest.approx(4.6467, abs=0.0001)
    assert result["payback_text"] == "4.65 years"


def test_payback_c_never_recovered(cash_flow):
    """(c) Development 20,000,000: never recovered within 5 years."""
    result = compute_finance(20_000_000, cash_flow, 0.10)
    assert result["payback"] is None
    assert result["payback_text"] == "Not recovered within 5 years"
    assert result["feasible"] is False


def test_payback_d_turns_negative_again(cash_flow):
    """(d) Recovers in year 3, then year 5 has a big recurring cost."""
    changed = copy.deepcopy(cash_flow)
    changed[4]["recurring_cost"] = 12_000_000          # year 5
    result = compute_finance(5_000_000, changed, 0.10)
    assert result["payback"] == pytest.approx(2.07, abs=0.01)
    assert result["payback_warning"] == (
        "Cumulative position turns negative again in Year 5"
    )


# ---- Undefined ratios and safety -----------------------------------------

def test_roi_and_bc_are_none_when_no_expenses():
    """No expenses at all: ROI and B/C are undefined (None)."""
    cash_flow = [{"year": y, "income": 1000, "recurring_cost": 0}
                 for y in range(1, 6)]
    result = compute_finance(0, cash_flow, 0.10)
    assert result["roi"] is None
    assert result["bc_ratio"] is None


def test_compute_finance_does_not_change_input(cash_flow):
    """The engine only reads its inputs, it never modifies them."""
    before = copy.deepcopy(cash_flow)
    compute_finance(10_000_000, cash_flow, 0.10)
    assert cash_flow == before


# ---- Before / after values from the expected-results table ----------------

@pytest.mark.parametrize("development, npv, payback", [
    (10_080_000, 534_202.95, 4.69),    # S1: A8 +5 days (BAC + delay cost)
    (10_036_000, 578_202.95, 4.67),    # S2: A14 +5 days
    (10_054_000, 560_202.95, 4.68),    # S3: A14 +2 units R2
    (10_113_200, 501_002.95, 4.71),    # Marble change (BAC + delay cost)
])
def test_scenarios_from_expected_table(cash_flow, development, npv, payback):
    """NPV and payback of the change scenarios."""
    result = compute_finance(development, cash_flow, 0.10)
    assert result["npv"] == pytest.approx(npv, abs=0.01)
    assert result["payback"] == pytest.approx(payback, abs=0.01)