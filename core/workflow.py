"""
core/workflow.py - Change-request lifecycle (owner: Abdallah Hijazi, Developer 5)

Jira: SCRUM-13 (create + operations), SCRUM-16 (approve / reject),
      SCRUM-18 (outdated analyses -> NEEDS_REANALYSIS)

Lifecycle of a change request (CR):

    DRAFT --analyse--> ANALYSED --approve--> APPROVED   (new baseline version)
                          |
                          +------reject---> REJECTED   (baselines untouched)

    When ANOTHER request is approved, every request that is still ANALYSED
    becomes NEEDS_REANALYSIS (its numbers were computed on an old baseline).
    It must be analysed again before it can be approved.

This module only manages statuses and rules. It does NOT calculate anything:
all numbers come from impact.analyse(); all saving goes through store.
"""

from datetime import datetime

from core import store
from core.engines import impact


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def _now():
    """Current time as an ISO text, e.g. '2026-12-14T19:05:12'."""
    return datetime.now().isoformat(timespec="seconds")


def _load(cr_id):
    """Read a change request from the database, or raise ValueError if missing."""
    cr = store.get_change_request(cr_id)
    if cr is None:
        raise ValueError(f"Change request {cr_id} not found")
    return cr


def _require_text(value, field_name):
    """decided_by and note are mandatory: reject None, '' and '   '."""
    if value is None or str(value).strip() == "":
        raise ValueError(f"{field_name} is required")
    return str(value).strip()


# ---------------------------------------------------------------------------
# SCRUM-13 / US-06: create a request and set its operations
# ---------------------------------------------------------------------------

def create_request(title, description):
    """Create a new change request with status DRAFT and save it."""
    cr = {
        "id": store.next_change_request_id(),   # "CR-001", "CR-002", ...
        "title": title,
        "description": description,
        "created_at": _now(),
        "status": "DRAFT",
        "operations": [],
        "ai_suggestion": None,
        "analysed_on_version": None,
        "impact": None,
        "decision_note": None,
        "decided_by": None,
        "decided_at": None,
        "resulting_version": None,
    }
    store.save_change_request(cr)
    return cr


def set_operations(cr_id, operations, ai_suggestion=None):
    """
    Replace the operations of a request.
    The operations are first tried on the latest baseline with
    impact.apply_operations(); if they are invalid it raises ValueError
    (the page shows that message with st.error) and nothing is saved.
    Any old analysis is now wrong, so the status goes back to DRAFT.
    """
    cr = _load(cr_id)
    if cr["status"] in ("APPROVED", "REJECTED"):
        raise ValueError(f"{cr_id} is already {cr['status']} and cannot be changed")

    latest = store.get_latest_baseline()
    impact.apply_operations(latest["snapshot"], operations)   # raises ValueError if invalid

    cr["operations"] = operations
    cr["ai_suggestion"] = ai_suggestion
    cr["status"] = "DRAFT"
    cr["impact"] = None
    cr["analysed_on_version"] = None
    store.save_change_request(cr)
    return cr


# ---------------------------------------------------------------------------
# Analyse (uses Mohamed's impact engine)
# ---------------------------------------------------------------------------

def analyse_request(cr_id):
    """
    Run the impact analysis on the LATEST baseline and store the result.
    Allowed from DRAFT, ANALYSED (re-run) and NEEDS_REANALYSIS.
    """
    cr = _load(cr_id)
    if cr["status"] not in ("DRAFT", "ANALYSED", "NEEDS_REANALYSIS"):
        raise ValueError(f"{cr_id} is {cr['status']} and cannot be analysed")
    if not cr["operations"]:
        raise ValueError("Add at least one operation before analysing")

    latest = store.get_latest_baseline()
    cr["impact"] = impact.analyse(latest["snapshot"], cr["operations"])
    cr["analysed_on_version"] = latest["version"]
    cr["status"] = "ANALYSED"
    store.save_change_request(cr)
    return cr


# ---------------------------------------------------------------------------
# SCRUM-16 / US-09: approve or reject
# SCRUM-18 / US-11: approval makes other analyses outdated
# ---------------------------------------------------------------------------

def approve_request(cr_id, decided_by, note):
    """
    Approve an ANALYSED request whose analysis was made on the latest baseline.
    Saves the what-if plan (impact["after_snapshot"]) as a new baseline version
    and returns that new version number.
    """
    decided_by = _require_text(decided_by, "decided_by")
    note = _require_text(note, "note")

    cr = _load(cr_id)
    if cr["status"] != "ANALYSED":
        raise ValueError(f"Only ANALYSED requests can be approved ({cr_id} is {cr['status']})")

    latest_version = store.get_latest_baseline()["version"]
    if cr["analysed_on_version"] != latest_version:
        raise ValueError(
            f"{cr_id} was analysed on v{cr['analysed_on_version']} but the latest "
            f"baseline is v{latest_version} - please analyse it again"
        )

    # 1) New immutable baseline (v2, v3, ...)
    new_version = store.save_baseline(cr["impact"]["after_snapshot"], cr_id)

    # 2) Record the decision on this request
    cr["status"] = "APPROVED"
    cr["decided_by"] = decided_by
    cr["decision_note"] = note
    cr["decided_at"] = _now()
    cr["resulting_version"] = new_version
    store.save_change_request(cr)

    # 3) US-11: every other ANALYSED request is now outdated
    for other in store.list_change_requests():
        if other["id"] != cr_id and other["status"] == "ANALYSED":
            other["status"] = "NEEDS_REANALYSIS"
            store.save_change_request(other)

    return new_version


def reject_request(cr_id, decided_by, note):
    """Reject an ANALYSED request. Baselines are not touched."""
    decided_by = _require_text(decided_by, "decided_by")
    note = _require_text(note, "note")

    cr = _load(cr_id)
    if cr["status"] != "ANALYSED":
        raise ValueError(f"Only ANALYSED requests can be rejected ({cr_id} is {cr['status']})")

    cr["status"] = "REJECTED"
    cr["decided_by"] = decided_by
    cr["decision_note"] = note
    cr["decided_at"] = _now()
    store.save_change_request(cr)
    return cr
