def compute_loading(snapshot, schedule):
    """
    Calculate daily resource demand for the project.

    Returns:
        daily: Daily demand for each resource.
        peak: Maximum daily demand for each resource.
        overallocations: Days when demand exceeds availability.
    """

    # Get the project finish day.
    finish_day = schedule["finish_day"]

    # Get project resources and activities.
    resources = snapshot["resources"]
    activities = snapshot["activities"]

    # Create an empty daily demand list for every resource.
    daily = {}

    for resource in resources:
        resource_id = resource["id"]
        daily[resource_id] = [0] * finish_day

    # Calculate daily resource demand.
    for activity in activities:

        activity_id = activity["id"]

        # Get the activity start and finish days.
        activity_schedule = schedule["activities"][activity_id]

        start_day = activity_schedule["es"]
        end_day = activity_schedule["ef"]

        # Add assigned resource units to each active day.
        for assignment in activity["assignments"]:

            resource_id = assignment["resource_id"]
            units = assignment["units"]

            for day in range(start_day, end_day):
                daily[resource_id][day] += units

    # Calculate the maximum demand for each resource.
    peak = {}

    for resource_id, demand in daily.items():
        peak[resource_id] = max(demand, default=0)

    # Find days when resource demand exceeds availability.
    overallocations = []

    for resource in resources:

        resource_id = resource["id"]
        available = resource["available_per_day"]

        for day, demand in enumerate(daily[resource_id]):

            if demand > available:

                overallocations.append({
                    "resource_id": resource_id,
                    "day": day,
                    "demand": demand,
                    "available": available
                })

    return {
        "daily": daily,
        "peak": peak,
        "overallocations": overallocations
    }