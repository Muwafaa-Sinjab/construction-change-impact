from core.engines.warning import evaluate_warning


THRESHOLDS = {
    "green_max_cost_increase": 0.02,
    "yellow_max_cost_increase": 0.05,
    "yellow_max_delay_days": 10,
}


def make_metrics(**overrides):
    data = {
        "delay_days": 0,
        "cost_increase_ratio": 0.0,
        "new_overallocation": False,
        "npv_after": 100.0,
        "payback_after": 4.5,
    }

    data.update(overrides)
    return data


def test_yellow_due_to_delay():
    result = evaluate_warning(
        make_metrics(delay_days=5, cost_increase_ratio=0.008),
        THRESHOLDS
    )

    assert result["level"] == "YELLOW"
    assert result["needs_client_approval"] is False


def test_green_with_small_cost_increase():
    result = evaluate_warning(
        make_metrics(cost_increase_ratio=0.0036),
        THRESHOLDS
    )

    assert result["level"] == "GREEN"


def test_yellow_due_to_overallocation():
    result = evaluate_warning(
        make_metrics(
            cost_increase_ratio=0.0054,
            new_overallocation=True
        ),
        THRESHOLDS
    )

    assert result["level"] == "YELLOW"


def test_yellow_due_to_cost_increase():
    result = evaluate_warning(
        make_metrics(cost_increase_ratio=0.03),
        THRESHOLDS
    )

    assert result["level"] == "YELLOW"


def test_red_due_to_excessive_delay():
    result = evaluate_warning(
        make_metrics(delay_days=12),
        THRESHOLDS
    )

    assert result["level"] == "RED"
    assert result["needs_client_approval"] is True


def test_red_due_to_cost_increase():
    result = evaluate_warning(
        make_metrics(cost_increase_ratio=0.06),
        THRESHOLDS
    )

    assert result["level"] == "RED"
    assert result["needs_client_approval"] is True


def test_red_due_to_negative_npv():
    result = evaluate_warning(
        make_metrics(npv_after=-1),
        THRESHOLDS
    )

    assert result["level"] == "RED"


def test_red_due_to_missing_payback():
    result = evaluate_warning(
        make_metrics(payback_after=None),
        THRESHOLDS
    )

    assert result["level"] == "RED"


def test_red_collects_all_triggered_reasons():
    result = evaluate_warning(
        make_metrics(
            delay_days=12,
            cost_increase_ratio=0.06,
            new_overallocation=True,
            npv_after=-1,
            payback_after=None
        ),
        THRESHOLDS
    )

    assert result["level"] == "RED"
    assert result["needs_client_approval"] is True
    assert len(result["reasons"]) == 5


def test_marble_example_is_yellow():
    result = evaluate_warning(
        make_metrics(delay_days=3, cost_increase_ratio=0.0113),
        THRESHOLDS,
    )
    assert result["level"] == "YELLOW"
    assert result["needs_client_approval"] is False
