from core import store


def test_init_creates_v1(tmp_path):
    store.init_db(str(tmp_path / "test.db"))
    latest = store.get_latest_baseline()
    assert latest["version"] == 1
    assert len(latest["snapshot"]["activities"]) == 15


def test_new_version_keeps_old_one(tmp_path):
    store.init_db(str(tmp_path / "test.db"))
    snapshot = store.get_latest_baseline()["snapshot"]
    snapshot["settings"]["daily_overhead"] = 5000
    assert store.save_baseline(snapshot, "CR-001") == 2
    assert store.get_baseline(1)["snapshot"]["settings"]["daily_overhead"] == 4000


def test_change_request_ids(tmp_path):
    store.init_db(str(tmp_path / "test.db"))
    assert store.next_change_request_id() == "CR-001"
    store.save_change_request({"id": "CR-001", "title": "Marble"})
    assert store.next_change_request_id() == "CR-002"