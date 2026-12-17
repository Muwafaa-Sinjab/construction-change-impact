"""
tests/test_ai.py - tests for core/ai.py (SCRUM-20)

The real Gemini API is NEVER called here. We replace ai._call_model with a
fake function (monkeypatch), or we delete the API key from the environment.
"""

import json

from core import ai

ACTIVITIES = [
    {"id": "A12", "name": "Structural frame"},
    {"id": "A13", "name": "Lobby flooring"},
    {"id": "A14", "name": "Painting"},
]

MESSAGE = "AI suggestion not available – please select activities manually"


def contains_number(value):
    """True if there is any int/float anywhere inside the value (True/False do not count)."""
    if isinstance(value, bool):
        return False
    if isinstance(value, (int, float)):
        return True
    if isinstance(value, dict):
        return any(contains_number(v) for v in value.values())
    if isinstance(value, list):
        return any(contains_number(v) for v in value)
    return False


def fake_model(monkeypatch, reply):
    """Set a fake key and make _call_model return `reply` (a dict) as JSON text."""
    monkeypatch.setenv("AI_API_KEY", "fake-key-for-tests")
    monkeypatch.setattr(ai, "_call_model", lambda prompt: json.dumps(reply))


def test_no_key_is_not_available(monkeypatch):
    monkeypatch.delenv("AI_API_KEY", raising=False)
    calls = []
    monkeypatch.setattr(ai, "_call_model", lambda prompt: calls.append(prompt) or "{}")

    result = ai.suggest_affected("Marble instead of ceramic", ACTIVITIES)

    assert result["available"] is False
    assert result["message"] == MESSAGE
    assert result["affected_activities"] == []
    assert result["suggested_ops"] == []
    assert calls == []          # without a key the model is not even called


def test_model_raises_exception(monkeypatch):
    monkeypatch.setenv("AI_API_KEY", "fake-key-for-tests")

    def broken(prompt):
        raise RuntimeError("no internet")

    monkeypatch.setattr(ai, "_call_model", broken)

    result = ai.suggest_affected("Marble instead of ceramic", ACTIVITIES)

    assert result["available"] is False
    assert result["message"] == MESSAGE


def test_model_returns_invalid_json(monkeypatch):
    monkeypatch.setenv("AI_API_KEY", "fake-key-for-tests")
    monkeypatch.setattr(ai, "_call_model", lambda prompt: "not json")

    result = ai.suggest_affected("Marble instead of ceramic", ACTIVITIES)

    assert result["available"] is False
    assert result["message"] == MESSAGE


def test_unknown_ids_unknown_ops_and_numbers_are_removed(monkeypatch):
    fake_model(monkeypatch, {
        "affected_activities": ["A13", "A99"],
        "suggested_ops": [
            {"op": "CHANGE_MATERIAL_COST", "activity_id": "A13", "delta_amount": 85000},
            {"op": "DELETE_ALL", "activity_id": "A13"},
            {"op": "CHANGE_DURATION", "activity_id": "A99"},
        ],
        "notes": "Flooring is affected",
    })

    result = ai.suggest_affected("Marble instead of ceramic", ACTIVITIES)

    assert result["available"] is True
    assert result["affected_activities"] == ["A13"]            # A99 dropped
    assert result["suggested_ops"] == [                        # DELETE_ALL, A99, delta_amount dropped
        {"op": "CHANGE_MATERIAL_COST", "activity_id": "A13"}
    ]
    assert contains_number(result) is False                    # no number anywhere


def test_marble_example_keeps_both_ops(monkeypatch):
    prompts = []
    monkeypatch.setenv("AI_API_KEY", "fake-key-for-tests")

    def fake_call(prompt):
        prompts.append(prompt)
        return json.dumps({
            "affected_activities": ["A13"],
            "suggested_ops": [
                {"op": "CHANGE_MATERIAL_COST", "activity_id": "A13"},
                {"op": "CHANGE_DURATION", "activity_id": "A13"},
            ],
            "notes": "Marble costs more and takes longer to install",
        })

    monkeypatch.setattr(ai, "_call_model", fake_call)

    result = ai.suggest_affected("Marble instead of ceramic in the lobby", ACTIVITIES)

    assert result["available"] is True
    assert result["message"] == ""
    assert result["affected_activities"] == ["A13"]
    assert result["suggested_ops"] == [
        {"op": "CHANGE_MATERIAL_COST", "activity_id": "A13"},
        {"op": "CHANGE_DURATION", "activity_id": "A13"},
    ]
    # Only the description, the "id - name" list and the op names are sent
    assert "Marble instead of ceramic in the lobby" in prompts[0]
    assert "A13 - Lobby flooring" in prompts[0]


def test_duplicates_removed_and_add_activity_has_no_id(monkeypatch):
    fake_model(monkeypatch, {
        "affected_activities": ["A13", "A13"],
        "suggested_ops": [
            {"op": "CHANGE_DURATION", "activity_id": "A13"},
            {"op": "CHANGE_DURATION", "activity_id": "A13"},
            {"op": "ADD_ACTIVITY", "activity_id": "A99"},
        ],
        "notes": "",
    })

    result = ai.suggest_affected("Add a drainage step", ACTIVITIES)

    assert result["affected_activities"] == ["A13"]
    assert result["suggested_ops"] == [
        {"op": "CHANGE_DURATION", "activity_id": "A13"},
        {"op": "ADD_ACTIVITY", "activity_id": None},
    ]


def test_nothing_left_after_cleaning_is_not_available(monkeypatch):
    fake_model(monkeypatch, {
        "affected_activities": ["A99"],
        "suggested_ops": [{"op": "DELETE_ALL", "activity_id": "A99"}],
        "notes": "nonsense",
    })

    result = ai.suggest_affected("Something", ACTIVITIES)

    assert result["available"] is False
    assert result["message"] == MESSAGE


def test_empty_description_is_not_available(monkeypatch):
    fake_model(monkeypatch, {"affected_activities": ["A13"], "suggested_ops": [], "notes": ""})

    result = ai.suggest_affected("   ", ACTIVITIES)

    assert result["available"] is False
