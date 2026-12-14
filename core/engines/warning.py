def evaluate_warning(metrics, thresholds):
    delay_days = metrics["delay_days"]
    cost_increase_ratio = metrics["cost_increase_ratio"]
    new_overallocation = metrics["new_overallocation"]
    npv_after = metrics["npv_after"]
    payback_after = metrics["payback_after"]

    red_reasons = []
    yellow_reasons = []

    if delay_days > thresholds["yellow_max_delay_days"]:
        red_reasons.append(
            f"Project delay exceeds {thresholds['yellow_max_delay_days']} days"
        )
    elif delay_days > 0:
        yellow_reasons.append(
            f"Project delay is {delay_days} days"
        )

    if cost_increase_ratio > thresholds["yellow_max_cost_increase"]:
        red_reasons.append(
            f"Cost increase exceeds {thresholds['yellow_max_cost_increase']:.0%}"
        )
    elif cost_increase_ratio > thresholds["green_max_cost_increase"]:
        yellow_reasons.append(
            f"Cost increase is {cost_increase_ratio:.2%}"
        )

    if new_overallocation:
        yellow_reasons.append("New resource overallocation detected")

    if npv_after < 0:
        red_reasons.append("NPV after the change is negative")

    if payback_after is None:
        red_reasons.append("Payback period is unavailable")

    if red_reasons:
        return {
            "level": "RED",
            "reasons": red_reasons + yellow_reasons,
            "needs_client_approval": True
        }

    if yellow_reasons:
        return {
            "level": "YELLOW",
            "reasons": yellow_reasons,
            "needs_client_approval": False
        }

    return {
        "level": "GREEN",
        "reasons": ["No warning conditions detected"],
        "needs_client_approval": False
    }