import copy

from core.charts import CRITICAL_COLOR, NON_CRITICAL_COLOR, gantt_figure
from core.engines.schedule import compute_schedule
from core.models import load_sample


def _build_sample_gantt():
    """Load the sample project, compute its schedule, and build the Gantt figure."""
    snapshot = load_sample()
    schedule = compute_schedule(snapshot)
    fig = gantt_figure(snapshot, schedule)
    bar = next(trace for trace in fig.data if trace.type == "bar")
    return snapshot, schedule, fig, bar


def _activity_index(labels, activity_id):
    """Find the bar index for a given activity ID (e.g., 'A13')."""
    for i, label in enumerate(labels):
        if label.split(" ", 1)[0] == activity_id:
            return i
    raise AssertionError(f"Activity {activity_id} not found in Gantt labels: {labels}")


def test_gantt_has_15_bars_for_sample():
    snapshot, _, _, bar = _build_sample_gantt()
    assert len(snapshot["activities"]) == 15
    assert len(bar.y) == 15
    assert len(bar.x) == 15
    assert len(bar.base) == 15


def test_gantt_a15_and_finish_line_at_223():
    _, schedule, fig, bar = _build_sample_gantt()
    finish_day = schedule["finish_day"]
    assert finish_day == 223

    labels = list(bar.y)
    a15_idx = _activity_index(labels, "A15")
    assert bar.base[a15_idx] + bar.x[a15_idx] == 223

    # Verify the vertical dashed finish line is drawn at day 223 with its label.
    assert any(shape.x0 == 223 and shape.x1 == 223 for shape in fig.layout.shapes)
    assert any("Finish: day 223" in (ann.text or "") for ann in fig.layout.annotations)


def test_gantt_critical_and_non_critical_colors():
    _, _, _, bar = _build_sample_gantt()
    labels = list(bar.y)
    colors = list(bar.marker.color)

    a13_idx = _activity_index(labels, "A13")
    a7_idx = _activity_index(labels, "A7")

    assert colors[a13_idx] == CRITICAL_COLOR
    assert colors[a7_idx] == NON_CRITICAL_COLOR
    assert colors[a13_idx] != colors[a7_idx]


def test_gantt_does_not_modify_snapshot_or_schedule():
    snapshot = load_sample()
    schedule = compute_schedule(snapshot)
    snapshot_before = copy.deepcopy(snapshot)
    schedule_before = copy.deepcopy(schedule)

    gantt_figure(snapshot, schedule)

    assert snapshot == snapshot_before
    assert schedule == schedule_before