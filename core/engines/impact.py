# Impact engine: apply a change to a COPY of the plan, then compare before and after
from core.engines.cost import compute_costs, delay_cost
from core.engines.finance import compute_finance
from core.engines.quality import flag_checks
from core.engines.resources import compute_loading
from core.engines.schedule import compute_schedule
from core.engines.warning import evaluate_warning
from core.models import OP_TYPES, copy_snapshot

ACTIVITY_KEYS = ["id", "name", "wbs_id", "duration", "predecessors",
                 "material_cost", "assignments"]


def _field(op, name):
    # read one field of an operation, with a clear message if it is missing
    if name not in op:
        raise ValueError(f"Operation {op.get('op')} is missing '{name}'")
    return op[name]


def _find_activity(plan, activity_id):
    for activity in plan["activities"]:
        if activity["id"] == activity_id:
            return activity
    raise ValueError(f"Activity {activity_id} does not exist")


def _check_resource(plan, resource_id):
    if resource_id not in [r["id"] for r in plan["resources"]]:
        raise ValueError(f"Resource {resource_id} does not exist")


def _change_duration(plan, op):
    activity = _find_activity(plan, _field(op, "activity_id"))
    delta = _field(op, "delta_days")
    if not isinstance(delta, int):
        raise ValueError("delta_days must be a whole number")
    new_duration = activity["duration"] + delta
    if new_duration <= 0:
        raise ValueError(f"Duration of {activity['id']} would become {new_duration}")
    activity["duration"] = new_duration


def _change_material_cost(plan, op):
    activity = _find_activity(plan, _field(op, "activity_id"))
    new_cost = activity["material_cost"] + _field(op, "delta_amount")
    if new_cost < 0:
        raise ValueError(f"Material cost of {activity['id']} would become negative")
    activity["material_cost"] = new_cost


def _change_resource(plan, op):
    activity = _find_activity(plan, _field(op, "activity_id"))
    resource_id = _field(op, "resource_id")
    delta = _field(op, "delta_units")
    _check_resource(plan, resource_id)

    assignments = activity["assignments"]
    current = None
    for assignment in assignments:
        if assignment["resource_id"] == resource_id:
            current = assignment

    new_units = delta if current is None else current["units"] + delta
    if new_units < 0:
        raise ValueError(f"Units of {resource_id} on {activity['id']} would become negative")

    if current is None:
        if new_units > 0:  # add the missing assignment
            assignments.append({"resource_id": resource_id, "units": new_units})
    elif new_units == 0:  # remove it
        assignments.remove(current)
    else:
        current["units"] = new_units


def _add_activity(plan, op):
    new = copy_snapshot(_field(op, "activity"))
    for key in ACTIVITY_KEYS:
        if key not in new:
            raise ValueError(f"New activity is missing '{key}'")

    ids = [a["id"] for a in plan["activities"]]
    if new["id"] in ids:
        raise ValueError(f"Activity {new['id']} already exists")
    if not isinstance(new["duration"], int) or new["duration"] <= 0:
        raise ValueError(f"Duration of {new['id']} must be a whole number above 0")
    if new["material_cost"] < 0:
        raise ValueError(f"Material cost of {new['id']} cannot be negative")
    for assignment in new["assignments"]:
        _check_resource(plan, assignment["resource_id"])
        if assignment["units"] < 0:
            raise ValueError(f"Units of {new['id']} cannot be negative")

    successors = op.get("successors") or []
    # a predecessor equal to the new id is a cycle, checked below
    for predecessor in new["predecessors"]:
        if predecessor != new["id"] and predecessor not in ids:
            raise ValueError(f"Activity {predecessor} does not exist")

    plan["activities"].append(new)
    for successor_id in successors:
        successor = _find_activity(plan, successor_id)
        if new["id"] not in successor["predecessors"]:
            successor["predecessors"].append(new["id"])

    try:
        compute_schedule(plan)  # fails if the dependencies form a loop
    except ValueError:
        raise ValueError(f"Adding {new['id']} creates a dependency cycle")


def apply_operations(snapshot, operations):
    """Return a NEW snapshot with all operations applied, in order."""
    plan = copy_snapshot(snapshot)
    handlers = {
        "CHANGE_DURATION": _change_duration,
        "CHANGE_MATERIAL_COST": _change_material_cost,
        "CHANGE_RESOURCE": _change_resource,
        "ADD_ACTIVITY": _add_activity,
    }
    for op in operations:
        if op.get("op") not in OP_TYPES:
            raise ValueError(f"Unknown operation type: {op.get('op')}")
        handlers[op["op"]](plan, op)
    return plan


def changed_activity_ids(operations):
    """Ids of the activities touched by the operations (no repeats)."""
    ids = []
    for op in operations:
        if op["op"] == "ADD_ACTIVITY":
            ids.append(op["activity"]["id"])
            ids.extend(op["activity"]["predecessors"])
        else:
            ids.append(op["activity_id"])
    return list(dict.fromkeys(ids))


def _row(key, label, before, after, rule):
    difference = None
    if before is not None and after is not None:
        difference = after - before
    return {"key": key, "label": label, "before": before, "after": after,
            "difference": difference, "rule": rule}


def analyse(snapshot, operations):
    """Run every engine on the plan before and after, and build the ImpactResult."""
    before = copy_snapshot(snapshot)
    after = apply_operations(snapshot, operations)

    # schedule
    schedule_before = compute_schedule(before)
    schedule_after = compute_schedule(after)
    finish_before = schedule_before["finish_day"]
    finish_after = schedule_after["finish_day"]
    delay_days = max(0, finish_after - finish_before)

    # cost
    bac_before = compute_costs(before)["bac"]
    bac_after = compute_costs(after)["bac"]
    late_cost = delay_cost(finish_before, finish_after,
                           before["settings"]["daily_overhead"])
    development_after = bac_after + late_cost
    increase_ratio = (development_after - bac_before) / bac_before

    # finance
    rate = before["settings"]["discount_rate"]
    finance_before = compute_finance(bac_before, before["cash_flow"], rate)
    finance_after = compute_finance(development_after, after["cash_flow"], rate)

    # resources: "new" = a (resource, day) that was not over-allocated before
    over_before = compute_loading(before, schedule_before)["overallocations"]
    over_after = compute_loading(after, schedule_after)["overallocations"]
    old_days = {(o["resource_id"], o["day"]) for o in over_before}
    new_over = any((o["resource_id"], o["day"]) not in old_days for o in over_after)

    warning = evaluate_warning(
        {"delay_days": delay_days, "cost_increase_ratio": increase_ratio,
         "new_overallocation": new_over, "npv_after": finance_after["npv"],
         "payback_after": finance_after["payback"]},
        before["settings"]["warning_thresholds"])

    metrics = [
        _row("finish_day", "Project finish (day)", finish_before, finish_after,
             "CPM (req. 8.1)"),
        _row("bac", "Budget at completion (TRY)", bac_before, bac_after,
             "Bottom-up cost (req. 8.2)"),
        _row("delay_cost", "Delay cost (TRY)", 0.0, late_cost,
             "Delay cost (req. 8.2)"),
        _row("npv", "NPV (TRY)", finance_before["npv"], finance_after["npv"],
             "NPV (req. 8.3)"),
        _row("roi", "ROI", finance_before["roi"], finance_after["roi"],
             "ROI (req. 8.3)"),
        _row("bc_ratio", "B/C ratio", finance_before["bc_ratio"],
             finance_after["bc_ratio"], "B/C (req. 8.3)"),
        _row("payback", "Payback (years)", finance_before["payback"],
             finance_after["payback"], "Payback (req. 8.4)"),
        _row("overallocated_days", "Over-allocated resource-days",
             len(over_before), len(over_after), "Resource loading (req. 8.5)"),
    ]

    return {
        "finish_before": finish_before,
        "finish_after": finish_after,
        "delay_days": delay_days,
        "critical_path_before": schedule_before["critical_path"],
        "critical_path_after": schedule_after["critical_path"],
        "bac_before": bac_before,
        "bac_after": bac_after,
        "delay_cost": late_cost,
        "development_cost_after": development_after,
        "cost_increase_ratio": increase_ratio,
        "finance_before": finance_before,
        "finance_after": finance_after,
        "overallocations_before": over_before,
        "overallocations_after": over_after,
        "new_overallocation": new_over,
        "quality_flags": flag_checks(after, changed_activity_ids(operations)),
        "warning": warning,
        "metrics": metrics,
        "after_snapshot": after,
    }