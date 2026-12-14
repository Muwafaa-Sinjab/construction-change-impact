"""
Critical Path Method (CPM) schedule engine for Construction Change Impact.
Computes ES, EF, LS, LF, slack, critical activities, project finish day,
and the ordered critical path without modifying the input snapshot.
"""

from collections import deque


def compute_schedule(snapshot: dict) -> dict:
    """
    Compute the CPM schedule for all activities in a project snapshot.
    """
    raw_activities = snapshot.get("activities", [])
    if not raw_activities:
        return {"activities": {}, "finish_day": 0, "critical_path": []}

    # 1. Index activities by ID and validate basic fields (duration > 0, unique IDs)
    activities_by_id = {}
    original_order = {}
    for index, act in enumerate(raw_activities):
        act_id = act["id"]
        if act_id in activities_by_id:
            raise ValueError(f"Duplicate activity ID found: '{act_id}'.")

        duration = act.get("duration", 0)
        if not isinstance(duration, int) or isinstance(duration, bool) or duration <= 0:
            raise ValueError(
                f"Activity '{act_id}' has invalid duration ({duration}); duration must be an integer > 0."
            )

        activities_by_id[act_id] = act
        original_order[act_id] = index

    # 2. Build dependency graph (predecessors -> successors) and validate predecessors
    successors = {act_id: [] for act_id in activities_by_id}
    in_degree = {act_id: 0 for act_id in activities_by_id}

    for act in raw_activities:
        act_id = act["id"]
        preds = act.get("predecessors", [])
        unique_preds = list(dict.fromkeys(preds))

        for pred_id in unique_preds:
            if pred_id not in activities_by_id:
                raise ValueError(
                    f"Activity '{act_id}' references unknown predecessor '{pred_id}'."
                )
            successors[pred_id].append(act_id)
            in_degree[act_id] += 1

    # 3. Topological sort (Kahn's algorithm) to order activities & detect cycles
    queue = deque([act_id for act_id in activities_by_id if in_degree[act_id] == 0])
    topo_order = []

    while queue:
        current_id = queue.popleft()
        topo_order.append(current_id)

        for succ_id in successors[current_id]:
            in_degree[succ_id] -= 1
            if in_degree[succ_id] == 0:
                queue.append(succ_id)

    if len(topo_order) != len(activities_by_id):
        raise ValueError("Cyclic dependency detected among project activities.")

    # 4. Forward pass: calculate Early Start (ES) and Early Finish (EF)
    es = {}
    ef = {}
    for act_id in topo_order:
        preds = activities_by_id[act_id].get("predecessors", [])
        if not preds:
            es[act_id] = 0
        else:
            es[act_id] = max(ef[p] for p in preds)
        ef[act_id] = es[act_id] + activities_by_id[act_id]["duration"]

    finish_day = max(ef.values())

    # 5. Backward pass: calculate Late Finish (LF), Late Start (LS), and Slack
    ls = {}
    lf = {}
    for act_id in reversed(topo_order):
        succs = successors[act_id]
        if not succs:
            lf[act_id] = finish_day
        else:
            lf[act_id] = min(ls[s] for s in succs)
        ls[act_id] = lf[act_id] - activities_by_id[act_id]["duration"]

    # 6. Assemble output dictionary without mutating input snapshot
    schedule_activities = {}
    critical_ids = []

    for act in raw_activities:
        act_id = act["id"]
        slack = ls[act_id] - es[act_id]
        is_critical = (slack == 0)

        schedule_activities[act_id] = {
            "es": es[act_id],
            "ef": ef[act_id],
            "ls": ls[act_id],
            "lf": lf[act_id],
            "slack": slack,
            "critical": is_critical,
        }
        if is_critical:
            critical_ids.append(act_id)

    critical_path = sorted(critical_ids, key=lambda aid: (es[aid], original_order[aid]))

    return {
        "activities": schedule_activities,
        "finish_day": finish_day,
        "critical_path": critical_path,
    }