from core.models import load_sample
from core.engines.quality import flag_checks


def test_quality_check_for_a13():
    snapshot = load_sample()

    result = flag_checks(snapshot, ["A13"])

    assert len(result) == 1
    assert result[0]["id"] == "Q6"
    assert result[0]["name"] == "Floor levelness check"


def test_quality_check_for_a3():
    snapshot = load_sample()

    result = flag_checks(snapshot, ["A3"])

    assert len(result) == 1
    assert result[0]["id"] == "Q2"
    assert result[0]["name"] == "Concrete strength test"


def test_no_changed_activities():
    snapshot = load_sample()

    result = flag_checks(snapshot, [])

    assert result == []
    