"""Unit tests for core/engines/schedule.py (SCRUM-3 / US-02)."""

import copy
import json
from pathlib import Path
import pytest

from core.engines.schedule import compute_schedule


def _sample_project_data() -> dict:
    """Load data/sample_project.json if present, otherwise return the exact contract sample."""
    sample_path = Path(__file__).resolve().parents[1] / "data" / "sample_project.json"
    if sample_path.exists():
        with sample_path.open("r", encoding="utf-8") as f:
            return json.load(f)

    return {
        "settings": {"project_name": "Sample 3-storey residential building"},
        "activities": [
            {"id": "A1", "name": "Site preparation", "duration": 10, "predecessors": []},
            {"id": "A2", "name": "Excavation", "duration": 12, "predecessors": ["A1"]},
            {"id": "A3", "name": "Foundations", "duration": 20, "predecessors": ["A2"]},
            {"id": "A4", "name": "Ground floor structure", "duration": 25, "predecessors": ["A3"]},
            {"id": "A5", "name": "First floor structure", "duration": 25, "predecessors": ["A4"]},
            {"id": "A6", "name": "Second floor structure", "duration": 25, "predecessors": ["A5"]},
            {"id": "A7", "name": "Roof and waterproofing", "duration": 15, "predecessors": ["A6"]},
            {"id": "A8", "name": "Masonry walls", "duration": 30, "predecessors": ["A6"]},
            {"id": "A9", "name": "Plumbing installation", "duration": 20, "predecessors": ["A8"]},
            {"id": "A10", "name": "Electrical installation", "duration": 20, "predecessors": ["A8"]},
            {"id": "A11", "name": "Plastering", "duration": 25, "predecessors": ["A9", "A10"]},
            {"id": "A12", "name": "Apartment flooring", "duration": 20, "predecessors": ["A11"]},
            {"id": "A13", "name": "Lobby flooring", "duration": 6, "predecessors": ["A12"]},
            {"id": "A14", "name": "Painting", "duration": 15, "predecessors": ["A11"]},
            {"id": "A15", "name": "Final inspection and handover", "duration": 5, "predecessors": ["A7", "A13", "A14"]},
        ],
    }


def test_hand_calculated_five_activity_example():
    """
    Hand-calculated 5-activity network (activities intentionally out of order):
      T1 (dur 4, preds [])       -> ES=0,  EF=4,  LS=0,  LF=4,  slack=0, critical=True
      T2 (dur 6, preds [T1])     -> ES=4,  EF=10, LS=4,  LF=10, slack=0, critical=True
      T3 (dur 3, preds [T1])     -> ES=4,  EF=7,  LS=7,  LF=10, slack=3, critical=False
      T4 (dur 5, preds [T2, T3]) -> ES=10, EF=15, LS=10, LF=15, slack=0, critical=True
      T5 (dur 2, preds [T3])     -> ES=7,  EF=9,  LS=13, LF=15, slack=6, critical=False
    Finish day = 15, Critical path = ["T1", "T2", "T4"].
    """
    snapshot = {
        "activities": [
            {"id": "T4", "name": "Integrate", "duration": 5, "predecessors": ["T2", "T3"]},
            {"id": "T5", "name": "Docs", "duration": 2, "predecessors": ["T3"]},
            {"id": "T1", "name": "Start", "duration": 4, "predecessors": []},
            {"id": "T3", "name": "Side task", "duration": 3, "predecessors": ["T1"]},
            {"id": "T2", "name": "Main task", "duration": 6, "predecessors": ["T1"]},
        ]
    }
    original_copy = copy.deepcopy(snapshot)

    result = compute_schedule(snapshot)

    assert snapshot == original_copy
    assert result["finish_day"] == 15
    assert result["critical_path"] == ["T1", "T2", "T4"]

    acts = result["activities"]
    assert acts["T1"] == {"es": 0, "ef": 4, "ls": 0, "lf": 4, "slack": 0, "critical": True}
    assert acts["T2"] == {"es": 4, "ef": 10, "ls": 4, "lf": 10, "slack": 0, "critical": True}
    assert acts["T3"] == {"es": 4, "ef": 7, "ls": 7, "lf": 10, "slack": 3, "critical": False}
    assert acts["T4"] == {"es": 10, "ef": 15, "ls": 10, "lf": 15, "slack": 0, "critical": True}
    assert acts["T5"] == {"es": 7, "ef": 9, "ls": 13, "lf": 15, "slack": 6, "critical": False}


def test_sample_project_schedule():
    """Verify exact oracle values on the 15-activity sample project."""
    snapshot = _sample_project_data()
    result = compute_schedule(snapshot)

    assert result["finish_day"] == 223
    assert result["activities"]["A13"]["critical"] is True
    assert result["activities"]["A13"]["slack"] == 0
    assert result["activities"]["A14"]["slack"] == 11
    assert result["activities"]["A14"]["critical"] is False
    assert result["activities"]["A7"]["slack"] == 86
    assert result["activities"]["A7"]["critical"] is False

    expected_critical = [
        "A1", "A2", "A3", "A4", "A5", "A6",
        "A8", "A9", "A10", "A11", "A12", "A13", "A15"
    ]
    assert result["critical_path"] == expected_critical


def test_cycle_raises_value_error():
    """Cyclic dependencies must raise ValueError with a clear message."""
    cyclic_snapshot = {
        "activities": [
            {"id": "A1", "duration": 5, "predecessors": ["A3"]},
            {"id": "A2", "duration": 4, "predecessors": ["A1"]},
            {"id": "A3", "duration": 3, "predecessors": ["A2"]},
        ]
    }
    with pytest.raises(ValueError, match="(?i)cyclic"):
        compute_schedule(cyclic_snapshot)


def test_unknown_predecessor_raises_value_error():
    """Referencing a non-existent predecessor must raise ValueError."""
    bad_pred_snapshot = {
        "activities": [
            {"id": "A1", "duration": 5, "predecessors": []},
            {"id": "A2", "duration": 4, "predecessors": ["A99"]},
        ]
    }
    with pytest.raises(ValueError, match="A99"):
        compute_schedule(bad_pred_snapshot)


@pytest.mark.parametrize("invalid_duration", [0, -5])
def test_non_positive_duration_raises_value_error(invalid_duration):
    """Activities with duration <= 0 must raise ValueError."""
    bad_dur_snapshot = {
        "activities": [
            {"id": "A1", "duration": invalid_duration, "predecessors": []},
        ]
    }
    with pytest.raises(ValueError, match="duration"):
        compute_schedule(bad_dur_snapshot)