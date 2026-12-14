"""
tests/test_workflow.py - tests for core/workflow.py (SCRUM-13, SCRUM-16, SCRUM-18)

- Every test uses its own temporary SQLite file (pytest's tmp_path),
  so data/app.db is never touched.
- impact.apply_operations and impact.analyse are replaced by small STUBS
  (monkeypatch). This tests the workflow rules only, and works even before
  Mohamed's impact engine is merged.
- TEMPORARY: while core/impact.py does not exist yet, an empty placeholder
  module is registered in memory (never written to disk), so
  "from core import impact" in workflow.py does not crash.
  When Mohamed merges the real impact.py, this block simply does nothing.

Run from the project root:   python -m pytest tests/test_workflow.py -v
"""

import copy
import importlib.util
import sys
import types

import pytest

# --- TEMPORARY placeholder for core/impact.py (delete once it is merged) ---
if importlib.util.find_spec("core.impact") is None:
    import core

    placeholder = types.ModuleType("core.impact")   # in memory only, no file
    sys.modules["core.impact"] = placeholder
    core.impact = placeholder

from core import impact, store, workflow  # noqa: E402  (must come after the block above)

MARBLE_OPS = [
    {"op": "CHANGE_MATERIAL_COST", "activity_id": "A13", "delta_amount": 85000},
    {"op": "CHANGE_DURATION", "activity_id": "A13", "delta_days": 3},
]


# --- stubs that follow the impact.py contract -------------------------------

def fake_apply_operations(snapshot, operations):
    """Stub: reject an unknown activity id, otherwise return a copy."""
    ids = [a["id"] for a in snapshot["activities"]]
    for op in operations:
        if op.get("activity_id") and op["activity_id"] not in ids:
            raise ValueError(f"Unknown activity {op['activity_id']}")
    return copy.deepcopy(snapshot)


def fake_analyse(snapshot, operations):
    """
    Stub with the exact contract signature: analyse(snapshot, operations) -> dict.
    Returns every ImpactResult key with dummy values. The numbers are NOT real
    (workflow never reads them); only after_snapshot matters for these tests.
    """
    after = fake_apply_operations(snapshot, operations)
    after["settings"]["project_name"] += " (changed)"   # so we can see it was saved
    return {
        "finish_before": 0, "finish_after": 0, "delay_days": 0,
        "critical_path_before": [], "critical_path_after": [],
        "bac_before": 0.0, "bac_after": 0.0, "delay_cost": 0.0,
        "development_cost_after": 0.0, "cost_increase_ratio": 0.0,
        "finance_before": {}, "finance_after": {},
        "overallocations_before": [], "overallocations_after": [],
        "new_overallocation": False,
        "quality_flags": [],
        "warning": {"level": "GREEN", "reasons": [], "needs_client_approval": False},
        "metrics": [],
        "after_snapshot": after,
    }


@pytest.fixture(autouse=True)
def setup(tmp_path, monkeypatch):
    """Fresh database with baseline v1 + stubbed impact engine for every test."""
    store.init_db(db_path=str(tmp_path / "test.db"))
    # raising=False: allowed even if the placeholder module has no such function yet
    monkeypatch.setattr(impact, "apply_operations", fake_apply_operations, raising=False)
    monkeypatch.setattr(impact, "analyse", fake_analyse, raising=False)


def make_analysed(title="Marble lobby"):
    """Helper: create a request, add operations and analyse it."""
    cr = workflow.create_request(title, "Client wants marble in the lobby")
    workflow.set_operations(cr["id"], MARBLE_OPS)
    return workflow.analyse_request(cr["id"])


# --- SCRUM-13: create + operations ------------------------------------------

def test_create_request_is_draft():
    cr = workflow.create_request("Marble lobby", "Client wants marble")
    assert cr["id"] == "CR-001"
    assert cr["status"] == "DRAFT"
    assert cr["operations"] == []
    assert store.get_change_request("CR-001")["title"] == "Marble lobby"


def test_set_operations_saves_and_returns_to_draft():
    cr = make_analysed()
    assert cr["status"] == "ANALYSED"
    cr = workflow.set_operations(cr["id"], MARBLE_OPS[:1], ai_suggestion={"notes": "x"})
    assert cr["status"] == "DRAFT"
    assert cr["impact"] is None
    assert store.get_change_request(cr["id"])["operations"] == MARBLE_OPS[:1]


def test_set_operations_invalid_raises_and_saves_nothing():
    cr = workflow.create_request("Bad", "Unknown activity")
    bad = [{"op": "CHANGE_DURATION", "activity_id": "A99", "delta_days": 2}]
    with pytest.raises(ValueError):
        workflow.set_operations(cr["id"], bad)
    assert store.get_change_request(cr["id"])["operations"] == []


def test_analyse_sets_status_and_version():
    cr = make_analysed()
    assert cr["status"] == "ANALYSED"
    assert cr["analysed_on_version"] == 1
    assert "after_snapshot" in cr["impact"]


def test_analyse_without_operations_raises():
    cr = workflow.create_request("Empty", "No operations")
    with pytest.raises(ValueError):
        workflow.analyse_request(cr["id"])


# --- SCRUM-16: approve / reject ---------------------------------------------

def test_approve_creates_v2():
    cr = make_analysed()
    version = workflow.approve_request(cr["id"], "Project manager", "Client agreed")
    assert version == 2
    assert store.get_latest_baseline()["version"] == 2
    assert store.get_latest_baseline()["snapshot"]["settings"]["project_name"].endswith("(changed)")
    saved = store.get_change_request(cr["id"])
    assert saved["status"] == "APPROVED"
    assert saved["resulting_version"] == 2
    assert saved["decided_by"] == "Project manager"
    assert saved["decided_at"] is not None


def test_approve_requires_analysed():
    cr = workflow.create_request("Draft only", "Not analysed")
    with pytest.raises(ValueError):
        workflow.approve_request(cr["id"], "PM", "ok")


@pytest.mark.parametrize("decided_by, note", [("", "ok"), ("PM", ""), ("   ", "ok"), ("PM", None)])
def test_decided_by_and_note_are_mandatory(decided_by, note):
    cr = make_analysed()
    with pytest.raises(ValueError):
        workflow.approve_request(cr["id"], decided_by, note)
    with pytest.raises(ValueError):
        workflow.reject_request(cr["id"], decided_by, note)


def test_reject_does_not_touch_baselines():
    cr = make_analysed()
    result = workflow.reject_request(cr["id"], "PM", "Too expensive")
    assert result["status"] == "REJECTED"
    assert store.get_latest_baseline()["version"] == 1
    assert len(store.list_baselines()) == 1


# --- SCRUM-18: outdated analyses --------------------------------------------

def test_outdated_analysis_after_other_approval():
    cr1 = make_analysed("CR one")      # CR-001 analysed on v1
    cr2 = make_analysed("CR two")      # CR-002 analysed on v1
    assert workflow.approve_request(cr1["id"], "PM", "ok") == 2

    assert store.get_change_request(cr2["id"])["status"] == "NEEDS_REANALYSIS"
    with pytest.raises(ValueError):
        workflow.approve_request(cr2["id"], "PM", "ok")

    # After re-analysis on v2 it can be approved -> v3
    cr2 = workflow.analyse_request(cr2["id"])
    assert cr2["analysed_on_version"] == 2
    assert workflow.approve_request(cr2["id"], "PM", "ok") == 3
