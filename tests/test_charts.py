from core.models import load_sample
from core.charts import resource_loading_figure
from core.engines.resources import compute_loading


def test_resource_loading_figure():
    snapshot = load_sample()

    # Create a simple schedule for testing.
    schedule = {
        "finish_day": 223,
        "activities": {
            "A1": {"es": 0, "ef": 10},
            "A2": {"es": 10, "ef": 22},
            "A3": {"es": 22, "ef": 42},
            "A4": {"es": 42, "ef": 67},
            "A5": {"es": 67, "ef": 92},
            "A6": {"es": 92, "ef": 117},
            "A7": {"es": 117, "ef": 132},
            "A8": {"es": 117, "ef": 147},
            "A9": {"es": 147, "ef": 167},
            "A10": {"es": 147, "ef": 167},
            "A11": {"es": 167, "ef": 192},
            "A12": {"es": 192, "ef": 212},
            "A13": {"es": 212, "ef": 218},
            "A14": {"es": 192, "ef": 207},
            "A15": {"es": 218, "ef": 223},
        }
    }

    loading = compute_loading(snapshot, schedule)

    figure = resource_loading_figure(loading, snapshot)

    # Check that a Plotly figure was returned.
    assert figure is not None

    # Each resource should have two traces:
    # one for demand and one for availability.
    assert len(figure.data) == 10

    # Check chart title.
    assert figure.layout.title.text == "Daily Resource Loading"