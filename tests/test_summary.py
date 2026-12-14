"""Unit tests for core/summary.py (SCRUM-19 / US-12)."""

from core.summary import build_client_summary


def test_marble_case_summary():
    """Verify exact summary output for the Marble lobby change request oracle."""
    marble_impact = {
        "finish_before": 223,
        "finish_after": 226,
        "delay_days": 3,
        "bac_before": 10000000.0,
        "bac_after": 10101200.0,
        "delay_cost": 12000.0,
        "development_cost_after": 10113200.0,
        "cost_increase_ratio": 0.01132,
        "finance_before": {
            "npv": 614202.95,
            "roi": 0.0571,
            "bc_ratio": 1.0571,
            "payback": 4.65,
            "feasible": True,
        },
        "finance_after": {
            "npv": 501002.95,
            "roi": 0.0461,
            "bc_ratio": 1.0461,
            "payback": 4.71,
            "feasible": True,
        },
        "quality_flags": [
            {
                "id": "Q6",
                "name": "Floor levelness check",
                "activity_ids": ["A12", "A13"],
            }
        ],
    }

    result = build_client_summary("Marble instead of ceramic in the lobby", marble_impact)

    expected = (
        "Changing *Marble instead of ceramic in the lobby* increases the project cost "
        "by 113,200 TRY (about 1.1%) and delays handover by 3 days. "
        "The project remains financially feasible (NPV 501,002.95 TRY); "
        "the payback period changes from 4.65 to 4.71 years. "
        "The following quality checks will be repeated: Floor levelness check."
    )
    assert result == expected


def test_no_delay_and_no_quality_flags():
    """When delay_days is 0 and quality_flags is empty, state no handover change and omit quality sentence."""
    impact_s2 = {
        "finish_before": 223,
        "finish_after": 223,
        "delay_days": 0,
        "bac_before": 10000000.0,
        "bac_after": 10036000.0,
        "delay_cost": 0.0,
        "development_cost_after": 10036000.0,
        "cost_increase_ratio": 0.0036,
        "finance_before": {"npv": 614202.95, "payback": 4.65, "feasible": True},
        "finance_after": {"npv": 578202.95, "payback": 4.67, "feasible": True},
        "quality_flags": [],
    }

    result = build_client_summary("Extend painting duration", impact_s2)

    assert "does not change the handover date" in result
    assert "36,000 TRY (about 0.4%)" in result
    assert "quality checks will be repeated" not in result


def test_negative_npv_and_unrecovered_payback():
    """When NPV < 0 and payback is None, state project is no longer feasible or recovered in 5 years."""
    major_impact = {
        "finish_before": 223,
        "finish_after": 238,
        "delay_days": 15,
        "bac_before": 10000000.0,
        "bac_after": 11200000.0,
        "delay_cost": 60000.0,
        "development_cost_after": 11260000.0,
        "cost_increase_ratio": 0.126,
        "finance_before": {"npv": 614202.95, "payback": 4.65, "feasible": True},
        "finance_after": {"npv": -250000.00, "payback": None, "feasible": False},
        "quality_flags": [
            {"id": "Q2", "name": "Concrete strength test", "activity_ids": ["A3"]},
            {"id": "Q7", "name": "Final handover inspection", "activity_ids": ["A15"]},
        ],
    }

    result = build_client_summary("Add basement level", major_impact)

    assert "delays handover by 15 days" in result
    assert "is no longer financially feasible (NPV -250,000.00 TRY)" in result
    assert "is no longer recovered within 5 years" in result
    assert (
        "The following quality checks will be repeated: Concrete strength test, Final handover inspection."
        in result
    )
