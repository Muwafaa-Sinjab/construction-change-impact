"""
Cost engine - SCRUM-10 / US-03

Calculates:
  1) Activity cost = sum(units x duration x daily rate) + material cost
  2) BAC (Budget At Completion) = sum of all activity costs
  3) Delay cost = number of delay days x daily overhead

Important: this file never modifies the snapshot, it only reads from it.
"""


def compute_costs(snapshot):
    """Return the cost of every activity and the total BAC."""

    # Build a quick lookup: resource id -> daily rate
    # Example: {"R1": 1200, "R2": 1800, ...}
    daily_rates = {}
    for resource in snapshot["resources"]:
        daily_rates[resource["id"]] = resource["daily_rate"]

    activities_result = {}  # the result for each activity goes here
    bac = 0.0               # running total for the whole project

    for activity in snapshot["activities"]:
        duration = activity["duration"]

        # Labour and equipment cost of this activity
        labour_equipment = 0.0
        for assignment in activity["assignments"]:
            resource_id = assignment["resource_id"]
            if resource_id not in daily_rates:
                raise ValueError(
                    f"Activity {activity['id']} uses unknown resource {resource_id}"
                )
            # units x duration x daily rate
            labour_equipment += assignment["units"] * duration * daily_rates[resource_id]

        material = float(activity["material_cost"])
        total = labour_equipment + material

        activities_result[activity["id"]] = {
            "labour_equipment": float(labour_equipment),
            "material": material,
            "total": float(total),
        }
        bac += total

    return {"activities": activities_result, "bac": float(bac)}


def delay_cost(finish_before, finish_after, daily_overhead):
    """Cost of the delay. If there is no delay (or the project finishes earlier), it is 0."""
    delay_days = max(0, finish_after - finish_before)
    return float(delay_days * daily_overhead)