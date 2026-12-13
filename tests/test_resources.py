from core.models import load_sample
from core.engines.resources import compute_loading


# Temporary schedule fixture based on the
# approved project schedule in our task brief.
SCHEDULE = {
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


def test_baseline_resource_peaks():
    snapshot = load_sample()

    loading = compute_loading(snapshot, SCHEDULE)

    assert loading["peak"] == {
        "R1": 18,
        "R2": 8,
        "R3": 6,
        "R4": 1,
        "R5": 1,
    }

    assert loading["overallocations"] == []


def test_resource_overallocation():
    snapshot = load_sample()

    # Increase A14 painting workers from 4 to 6.
    for activity in snapshot["activities"]:
        if activity["id"] == "A14":
            activity["assignments"][0]["units"] = 6

    loading = compute_loading(snapshot, SCHEDULE)

    r2_overallocations = [
        item for item in loading["overallocations"]
        if item["resource_id"] == "R2"
    ]

    assert len(r2_overallocations) == 15

    for item in r2_overallocations:
        assert item["demand"] == 10
        assert item["available"] == 8

    assert [
        item["day"] for item in r2_overallocations
    ] == list(range(192, 207))