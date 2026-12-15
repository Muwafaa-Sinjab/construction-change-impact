"""
Plain-language client summary builder (SCRUM-19 / US-12).
Generates a deterministic English summary strictly from calculated ImpactResult numbers.
"""


def _format_money(amount: float) -> str:
    """Format currency values cleanly without unnecessary .00 on whole numbers."""
    abs_val = abs(amount)
    if abs_val.is_integer():
        return f"{abs_val:,.0f}"
    return f"{abs_val:,.2f}"


def build_client_summary(title: str, impact: dict) -> str:
    """
    Build a plain-language English summary of a change request's impact.

    Args:
        title: Title of the change request (e.g. "Marble instead of ceramic in the lobby").
        impact: ImpactResult dictionary produced by core.engines.impact.analyse().

    Returns:
        Formatted English summary string using only values from `impact`.
    """
    # 1. Cost difference and percentage
    bac_before = float(impact.get("bac_before", 0.0))
    if "development_cost_after" in impact:
        dev_cost_after = float(impact["development_cost_after"])
    else:
        dev_cost_after = float(impact.get("bac_after", bac_before)) + float(
            impact.get("delay_cost", 0.0)
        )

    cost_diff = dev_cost_after - bac_before
    if "cost_increase_ratio" in impact and impact["cost_increase_ratio"] is not None:
        ratio = float(impact["cost_increase_ratio"])
    else:
        ratio = (cost_diff / bac_before) if bac_before else 0.0

    pct = abs(ratio) * 100.0
    cost_str = _format_money(cost_diff)

    if cost_diff > 0:
        cost_phrase = f"increases the project cost by {cost_str} TRY (about {pct:.1f}%)"
    elif cost_diff < 0:
        cost_phrase = f"decreases the project cost by {cost_str} TRY (about {pct:.1f}%)"
    else:
        cost_phrase = "keeps the project cost unchanged"

    # 2. Schedule delay
    delay_days = int(impact.get("delay_days", 0))
    if delay_days > 0:
        day_word = "day" if delay_days == 1 else "days"
        delay_phrase = f"delays handover by {delay_days} {day_word}"
    else:
        delay_phrase = "does not change the handover date"

    sentence_1 = f"Changing *{title}* {cost_phrase} and {delay_phrase}."

    # 3. Financial feasibility (NPV) and payback period
    finance_before = impact.get("finance_before", {})
    finance_after = impact.get("finance_after", {})

    npv_after = float(finance_after.get("npv", 0.0))
    is_feasible = finance_after.get("feasible", npv_after >= 0)

    if is_feasible and npv_after >= 0:
        feasibility_phrase = (
            f"The project remains financially feasible (NPV {npv_after:,.2f} TRY)"
        )
    else:
        feasibility_phrase = (
            f"The project is no longer financially feasible (NPV {npv_after:,.2f} TRY)"
        )

    payback_before = finance_before.get("payback")
    payback_after = finance_after.get("payback")

    if payback_after is None:
        if payback_before is not None:
            payback_phrase = (
                f"the payback period (previously {payback_before:.2f} years) "
                "is no longer recovered within 5 years"
            )
        else:
            payback_phrase = "the investment is no longer recovered within 5 years"
    else:
        if payback_before is not None:
            payback_phrase = (
                f"the payback period changes from {payback_before:.2f} "
                f"to {payback_after:.2f} years"
            )
        else:
            payback_phrase = f"the payback period is {payback_after:.2f} years"

    sentence_2 = f"{feasibility_phrase}; {payback_phrase}."

    # 4. Quality re-inspection checks (omit sentence if none)
    quality_flags = impact.get("quality_flags", [])
    check_names = [
        flag["name"] if isinstance(flag, dict) else str(flag)
        for flag in quality_flags
    ]

    sentences = [sentence_1, sentence_2]
    if check_names:
        checks_list = ", ".join(check_names)
        sentences.append(
            f"The following quality checks will be repeated: {checks_list}."
        )

    return " ".join(sentences)
    