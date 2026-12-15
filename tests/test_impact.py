import json

import pytest

from core import store, workflow
from core.engines import impact
from core.models import load_sample


def duration(activity_id, days):
    return {"op": "CHANGE_DURATION", "activity_id": activity_id, "delta_days": days}


def material(activity_id, amount):
    return {"op": "CHANGE_MATERIAL_COST", "activity_id": activity_id, "delta_amount": amount}


def resource(activity_id, resource_id, units):
    return {"op": "CHANGE_RESOURCE", "activity_id": activity_id,
            "resource_id": resource_id, "delta_units": units}


def add(activity_id, predecessors, successors=None):
    activity = {"id": activity_id, "name": "Extra", "wbs_id": "W5", "duration": 2,
                "predecessors": predecessors, "material_cost": 1000, "assignments": []}
    return {"op": "ADD_ACTIVITY", "activity": activity, "successors": successors or []}


MARBLE = [material("A13", 85000), duration("A13", 3)]

# operations, finish, BAC, delay cost, NPV, payback, warning level
CASES = [
    ([duration("A8", 5)], 228, 10060000, 20000, 534202.95, 4.69, "YELLOW"),
    ([duration("A14", 5)], 223, 10036000, 0, 578202.95, 4.67, "GREEN"),
    ([resource("A14", "R2", 2)], 223, 10054000, 0, 560202.95, 4.68, "YELLOW"),
    (MARBLE, 226, 10101200, 12000, 501002.95, 4.71, "YELLOW"),
]


@pytest.mark.parametrize("ops,finish,bac,late,npv,payback,level", CASES)
def test_expected_results(ops, finish, bac, late, npv, payback, level):
    result = impact.analyse(load_sample(), ops)
    assert result["finish_after"] == finish
    assert result["bac_after"] == bac
    assert result["delay_cost"] == late
    assert round(result["finance_after"]["npv"], 2) == npv
    assert round(result["finance_after"]["payback"], 2) == payback
    assert result["warning"]["level"] == level


def test_baseline_values_and_snapshot_not_modified():
    snapshot = load_sample()
    original = json.dumps(snapshot)
    result = impact.analyse(snapshot, MARBLE)
    assert json.dumps(snapshot) == original
    assert result["finish_before"] == 223
    assert result["bac_before"] == 10000000
    assert round(result["finance_before"]["npv"], 2) == 614202.95
    assert result["overallocations_before"] == []
    assert "Q6" in [check["id"] for check in result["quality_flags"]]


def test_s3_overallocation_days():
    result = impact.analyse(load_sample(), [resource("A14", "R2", 2)])
    days = [o["day"] for o in result["overallocations_after"]]
    assert result["new_overallocation"] is True
    assert days == list(range(192, 207))


def test_resource_added_and_removed():
    plan = impact.apply_operations(load_sample(), [resource("A14", "R1", 2),
                                                   resource("A14", "R2", -4)])
    a14 = [a for a in plan["activities"] if a["id"] == "A14"][0]
    assert a14["assignments"] == [{"resource_id": "R1", "units": 2}]


def test_add_activity():
    ops = [add("A16", ["A13"], ["A15"])]
    plan = impact.apply_operations(load_sample(), ops)
    a15 = [a for a in plan["activities"] if a["id"] == "A15"][0]
    assert "A16" in a15["predecessors"]
    assert impact.changed_activity_ids(ops) == ["A16", "A13"]


@pytest.mark.parametrize("op,message", [
    (duration("A99", 1), "Activity A99 does not exist"),
    (duration("A13", -6), "Duration of A13 would become 0"),
    (material("A13", -999999), "would become negative"),
    (resource("A13", "R2", -9), "would become negative"),
    (resource("A13", "R9", 1), "Resource R9 does not exist"),
    (add("A13", []), "already exists"),
    (add("A16", ["A99"]), "Activity A99 does not exist"),
    (add("A16", ["A15"], ["A1"]), "Adding A16 creates a dependency cycle"),
    ({"op": "DELETE"}, "Unknown operation type"),
])
def test_validation_errors(op, message):
    with pytest.raises(ValueError, match=message):
        impact.apply_operations(load_sample(), [op])


def test_create_analyse_approve(tmp_path):
    store.init_db(str(tmp_path / "test.db"))
    cr = workflow.create_request("Marble", "Marble in the lobby")
    workflow.set_operations(cr["id"], MARBLE)
    workflow.analyse_request(cr["id"])
    assert workflow.approve_request(cr["id"], "PM", "Client agreed") == 2