"""
Read-only Baseline Versions & Change Log Page (SCRUM-17 / US-10).
Displays stored baseline versions, the change request log, and a read-only
selector to inspect the activity schedule table of any saved version without
modifying historical snapshots or core modules.
"""

import pandas as pd
import streamlit as st

from core import store
from core.engines.cost import compute_costs
from core.engines.schedule import compute_schedule

try:
    st.set_page_config(page_title="History & Change Log", layout="wide")
except Exception:
    pass

# Initialize database and read stored records (read-only)
store.init_db()
baselines = store.list_baselines()
change_requests = store.list_change_requests()


def _fmt_version(val) -> str:
    """Format a version value as vN while keeping empty values as '—'."""
    if val is None or val == "":
        return "—"
    text = str(val)
    return text if text.lower().startswith("v") else f"v{text}"


def _or_dash(val):
    """Return '—' only when value is None or an empty string."""
    return "—" if val is None or val == "" else val


# --- Header ---
st.title("Baseline History & Change Log")
st.caption("Read-Only View | Stored baseline versions are never modified.")
st.info(
    "Every approved change request creates a new baseline version (v2, v3, ...). "
    "Previous versions remain intact and viewable."
)

if not baselines:
    st.warning("No baseline versions found in the database.")
    st.stop()

cr_by_id = {
    cr["id"]: cr
    for cr in change_requests
    if isinstance(cr, dict) and cr.get("id")
}

# --- 1. Baseline Versions Table ---
st.subheader("Baseline Versions")
version_rows = []
for b in baselines:
    ver = b.get("version")
    cr_id = b.get("change_request_id")
    linked_cr = cr_by_id.get(cr_id) if cr_id else None

    if cr_id:
        origin_label = str(cr_id)
        decision = linked_cr.get("status") if linked_cr else None
        decided_by = linked_cr.get("decided_by") if linked_cr else None
    else:
        origin_label = "Initial sample"
        decision = "—"
        decided_by = "—"

    version_rows.append(
        {
            "Version": _fmt_version(ver),
            "Created At": _or_dash(b.get("created_at")),
            "Change Request": origin_label,
            "Decision": _or_dash(decision),
            "Decided By": _or_dash(decided_by),
        }
    )

st.dataframe(pd.DataFrame(version_rows), width="stretch", hide_index=True)

st.divider()

# --- 2. Change Request Log ---
st.subheader("Change Log")
cr_rows = []
for cr in change_requests:
    if not isinstance(cr, dict):
        continue

    cr_rows.append(
        {
            "ID": _or_dash(cr.get("id")),
            "Title": _or_dash(cr.get("title")),
            "Status": _or_dash(cr.get("status")),
            "Analysed on Version": _fmt_version(cr.get("analysed_on_version")),
            "Decided By": _or_dash(cr.get("decided_by")),
            "Decided At": _or_dash(cr.get("decided_at")),
            "Decision Reason": _or_dash(cr.get("decision_note")),
            "Resulting Version": _fmt_version(cr.get("resulting_version")),
        }
    )

if not cr_rows:
    st.info(
        "No change requests have been submitted yet. "
        "Change requests and their decisions will appear here once recorded."
    )
else:
    st.dataframe(pd.DataFrame(cr_rows), width="stretch", hide_index=True)

st.divider()

# --- 3. Read-Only Version Activity Table Selector ---
st.subheader("View Baseline Version Activities")
version_numbers = [b["version"] for b in baselines]
version_labels = {
    b["version"]: (
        f"v{b['version']} — {b['change_request_id']}"
        if b.get("change_request_id")
        else f"v{b['version']} — Initial sample"
    )
    for b in baselines
}

selected_version = st.selectbox(
    "Select a baseline version to inspect (read-only)",
    options=version_numbers,
    index=len(version_numbers) - 1,
    format_func=lambda v: version_labels.get(v, f"v{v}"),
)

selected_baseline = store.get_baseline(selected_version)
if not selected_baseline or "snapshot" not in selected_baseline:
    st.error(f"Could not load baseline v{selected_version}.")
    st.stop()

snapshot = selected_baseline["snapshot"]
schedule = compute_schedule(snapshot)
costs = compute_costs(snapshot)

finish_day = schedule.get("finish_day", schedule.get("finish", 0))
origin_text = selected_baseline.get("change_request_id") or "Initial sample"
m1, m2, m3, m4 = st.columns(4)
m1.metric("Version", _fmt_version(selected_baseline["version"]))
m2.metric("Origin", origin_text)
m3.metric("Finish Day", f"{finish_day} days")
m4.metric("Budget at Completion (BAC)", f"{costs['bac']:,.2f} TRY")

critical_path_str = " → ".join(schedule.get("critical_path", []))
st.info(f"**Critical Path ({_fmt_version(selected_baseline['version'])}):** {critical_path_str}")

sched_activities = schedule.get("activities", {})
activity_costs = costs.get("activities", {}) if isinstance(costs.get("activities"), dict) else {}

activity_rows = []
for act in snapshot.get("activities", []):
    aid = act["id"]
    s_info = sched_activities.get(aid, {})
    preds = ", ".join(act.get("predecessors", [])) or "—"
    is_crit = s_info.get("critical", s_info.get("is_critical", False))
    row = {
        "ID": aid,
        "WBS": act.get("wbs_id", ""),
        "Activity": act.get("name", ""),
        "Duration (days)": act.get("duration", 0),
        "Predecessors": preds,
        "ES": s_info.get("es"),
        "EF": s_info.get("ef"),
        "LS": s_info.get("ls"),
        "LF": s_info.get("lf"),
        "Slack": s_info.get("slack"),
        "Critical": "Yes" if is_crit else "No",
    }
    if aid in activity_costs:
        cost_entry = activity_costs[aid]
        row["Cost (TRY)"] = (
            cost_entry.get("total", cost_entry) if isinstance(cost_entry, dict) else cost_entry
        )
    activity_rows.append(row)

st.dataframe(pd.DataFrame(activity_rows), width="stretch", hide_index=True)