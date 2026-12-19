"""
core/ai.py - Optional AI suggestion (owner: Abdallah Hijazi, Developer 5)

Jira: SCRUM-20 (US-13, FR-18, FR-20)

The AI only SUGGESTS which activities are affected and which operation type
fits. It never produces a number. The manager clicks "Use" and types every
number himself.

suggest_affected() ALWAYS returns a dict and NEVER raises. If anything goes
wrong (no key, no internet, package missing, bad answer) the page simply shows
the message and the manager works manually, exactly as before.
"""

import json
import os

from dotenv import load_dotenv

from core.models import OP_TYPES

# --- Settings (the only place to change them) ------------------------------
DEFAULT_MODEL = "gemini-3.5-flash-lite"   # used when AI_MODEL in .env is empty
TIMEOUT_MS = 15000                   # give up after 15 seconds (SDK uses milliseconds)
NOT_AVAILABLE = "AI suggestion not available – please select activities manually"

# Read the .env file ONCE when the module is imported.
# (AI_API_KEY and AI_MODEL are never written in the code.)
load_dotenv()


def _unavailable():
    """The 'AI cannot help' answer. The page then shows the message."""
    return {"available": False, "affected_activities": [], "suggested_ops": [],
            "notes": "", "message": NOT_AVAILABLE}


def _build_prompt(description, activities):
    """Text sent to the model: description + 'id - name' list + the 4 op names. Nothing else."""
    lines = "\n".join(f"{a['id']} - {a['name']}" for a in activities)
    return (
        "You help a construction project manager.\n"
        f"Change description:\n{description[:2000]}\n\n"
        f"Activities (id - name):\n{lines}\n\n"
        f"Allowed operation types: {', '.join(OP_TYPES)}\n\n"
        "Say which activities are affected and which operation type fits each one. "
        "Do NOT give any numbers, costs or durations. "
        "Answer ONLY with JSON in this form: "
        '{"affected_activities": ["A1"], '
        '"suggested_ops": [{"op": "CHANGE_DURATION", "activity_id": "A1"}], '
        '"notes": "short explanation"}'
    )


def _call_model(prompt):
    """
    The real call to Google Gemini. It returns the answer text.
    It is a separate small function so the tests can replace it (monkeypatch).
    The SDK is imported HERE, so the app still runs if google-genai is missing
    (the ImportError is caught in suggest_affected).
    """
    from google import genai
    from google.genai import types

    api_key = os.getenv("AI_API_KEY", "").strip()
    model = os.getenv("AI_MODEL", "").strip() or DEFAULT_MODEL

    client = genai.Client(api_key=api_key,
                          http_options=types.HttpOptions(timeout=TIMEOUT_MS))
    response = client.models.generate_content(
        model=model,
        contents=prompt,
        config=types.GenerateContentConfig(response_mime_type="application/json"),
    )
    return response.text


def _clean(data, activities):
    """
    Keep only what is safe: known ids, known op types, no duplicates.
    We build NEW dicts with only the keys we want, so any extra field the model
    adds (like "delta_amount": 85000) is dropped automatically.
    """
    if not isinstance(data, dict):
        return None
    known_ids = {a["id"] for a in activities}

    affected = []
    raw_ids = data.get("affected_activities")
    for activity_id in raw_ids if isinstance(raw_ids, list) else []:
        if isinstance(activity_id, str) and activity_id in known_ids \
                and activity_id not in affected:
            affected.append(activity_id)

    ops = []
    raw_ops = data.get("suggested_ops")
    for item in raw_ops if isinstance(raw_ops, list) else []:
        if not isinstance(item, dict):
            continue
        op = item.get("op")
        if not isinstance(op, str) or op not in OP_TYPES:
            continue                                  # unknown type -> drop
        if op == "ADD_ACTIVITY":
            activity_id = None                        # a new activity has no id yet
        else:
            activity_id = item.get("activity_id")
            if not isinstance(activity_id, str) or activity_id not in known_ids:
                continue                              # unknown activity -> drop
            if activity_id not in affected:
                affected.append(activity_id)
        entry = {"op": op, "activity_id": activity_id}
        if entry not in ops:                          # remove duplicates
            ops.append(entry)

    notes = data.get("notes")
    notes = notes.strip()[:500] if isinstance(notes, str) else ""
    return {"affected_activities": affected, "suggested_ops": ops, "notes": notes}


def suggest_affected(description, activities):
    """
    Ask the AI which activities / operation types are affected.
    activities = snapshot["activities"] (dicts with "id" and "name").
    Returns {"available", "affected_activities", "suggested_ops", "notes", "message"}.
    """
    try:
        if not os.getenv("AI_API_KEY", "").strip():
            return _unavailable()                     # no key
        if not description or not description.strip():
            return _unavailable()                     # nothing to analyse

        answer = _call_model(_build_prompt(description.strip(), activities))
        result = _clean(json.loads(answer), activities)   # invalid JSON -> exception

        if result is None or (not result["affected_activities"]
                              and not result["suggested_ops"]):
            return _unavailable()                     # nothing useful left

        result["available"] = True
        result["message"] = ""
        return result
    except Exception:
        # ImportError, network, timeout, invalid JSON, ...: never crash the app
        return _unavailable()
