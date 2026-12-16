"""
pages/2_New_Change.py - New Change page (owner: Abdallah Hijazi, Developer 5)

Jira: SCRUM-13 (US-06 Create a change request with operations)

Flow of the page:
  1. The manager types a title + description and clicks "Create request"
     -> workflow.create_request()  (status DRAFT)
  2. The manager adds operations (4 types) one by one.
     They are kept in st.session_state["ops"] until "Analyse" is clicked.
  3. "Analyse" -> workflow.set_operations() + workflow.analyse_request()
     -> st.session_state["current_cr_id"] is set and we open the Impact page.

This page calculates nothing. All numbers come from core/impact.py.
(No AI button in Sprint 1, so ai_suggestion is always None.)
"""

import streamlit as st

from core import store, workflow
from core.models import OP_TYPES

store.init_db()   # safe to call many times

st.title("New change request")

latest = store.get_latest_baseline()
snapshot = latest["snapshot"]
st.caption(f"The change will be analysed on baseline v{latest['version']}.")

# Values that must survive a page rerun live in st.session_state
st.session_state.setdefault("ops", [])      # operations added so far
st.session_state.setdefault("form_n", 0)    # counter used to reset the input fields
ops = st.session_state["ops"]


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------

def describe(op):
    """One readable line for an operation (used in the list)."""
    kind = op["op"]
    if kind == "CHANGE_DURATION":
        return f"Duration of {op['activity_id']}: {op['delta_days']:+d} days"
    if kind == "CHANGE_MATERIAL_COST":
        return f"Material cost of {op['activity_id']}: {op['delta_amount']:+,.2f} TRY"
    if kind == "CHANGE_RESOURCE":
        return (f"Resource {op['resource_id']} on {op['activity_id']}: "
                f"{op['delta_units']:+d} units")
    activity = op["activity"]
    return f"Add activity {activity['id']} ({activity['name']}), {activity['duration']} days"


def next_free_id(names):
    """Suggest the next activity id, e.g. A16 when A15 is the highest."""
    numbers = [int(i[1:]) for i in names if i[0] == "A" and i[1:].isdigit()]
    return f"A{max(numbers, default=0) + 1}"


# ---------------------------------------------------------------------------
# Step 1: title + description  (creates the DRAFT request)
# ---------------------------------------------------------------------------

cr_id = st.session_state.get("draft_cr_id")

if cr_id is None:
    st.subheader("1. Describe the change")
    title = st.text_input("Title", placeholder="e.g. Marble instead of ceramic in the lobby")
    description = st.text_area("Description")
    if st.button("Create request", type="primary"):
        if title.strip() == "":
            st.error("Title is required")
        else:
            new_cr = workflow.create_request(title.strip(), description.strip())
            st.session_state["draft_cr_id"] = new_cr["id"]
            st.session_state["ops"] = []
            st.rerun()
    st.stop()   # nothing else is shown until the request exists

cr = store.get_change_request(cr_id)
st.subheader(f"{cr_id}: {cr['title']}")
if cr["description"]:
    st.write(cr["description"])
if st.button("Start a different request"):
    st.session_state.pop("draft_cr_id")
    st.session_state["ops"] = []
    st.rerun()

# Names for the selectboxes: baseline activities + activities added in this request
activity_names = {a["id"]: a["name"] for a in snapshot["activities"]}
for op in ops:
    if op["op"] == "ADD_ACTIVITY":
        activity_names[op["activity"]["id"]] = op["activity"]["name"]
activity_ids = list(activity_names)
resource_names = {r["id"]: r["name"] for r in snapshot["resources"]}
wbs_names = {w["id"]: w["name"] for w in snapshot["wbs"]}


def show_activity(activity_id):
    return f"{activity_id} - {activity_names[activity_id]}"


# ---------------------------------------------------------------------------
# Step 2: add one operation
# ---------------------------------------------------------------------------

st.subheader("2. Add an operation")
n = st.session_state["form_n"]   # part of every field key; +1 after each add = empty fields
op_type = st.selectbox("Operation type", OP_TYPES, key="op_type")

candidate = None   # the operation dict, built in the exact format impact.py expects
problem = None     # a message if the input is not usable

if op_type == "CHANGE_DURATION":
    activity_id = st.selectbox("Activity", activity_ids, format_func=show_activity,
                               key=f"dur_activity_{n}")
    delta_days = st.number_input("Change in duration (days, can be negative)",
                                 min_value=-1000, max_value=1000, value=0, step=1,
                                 key=f"dur_delta_{n}")
    if delta_days == 0:
        problem = "Enter a change in days other than 0"
    else:
        candidate = {"op": "CHANGE_DURATION", "activity_id": activity_id,
                     "delta_days": int(delta_days)}

elif op_type == "CHANGE_MATERIAL_COST":
    activity_id = st.selectbox("Activity", activity_ids, format_func=show_activity,
                               key=f"mat_activity_{n}")
    delta_amount = st.number_input("Change in material cost (TRY, can be negative)",
                                   value=0.0, step=1000.0, key=f"mat_delta_{n}")
    if delta_amount == 0:
        problem = "Enter an amount other than 0"
    else:
        candidate = {"op": "CHANGE_MATERIAL_COST", "activity_id": activity_id,
                     "delta_amount": delta_amount}

elif op_type == "CHANGE_RESOURCE":
    activity_id = st.selectbox("Activity", activity_ids, format_func=show_activity,
                               key=f"res_activity_{n}")
    resource_id = st.selectbox("Resource", list(resource_names),
                               format_func=lambda r: f"{r} - {resource_names[r]}",
                               key=f"res_resource_{n}")
    delta_units = st.number_input("Change in units (can be negative)",
                                  min_value=-100, max_value=100, value=0, step=1,
                                  key=f"res_delta_{n}")
    if delta_units == 0:
        problem = "Enter a change in units other than 0"
    else:
        candidate = {"op": "CHANGE_RESOURCE", "activity_id": activity_id,
                     "resource_id": resource_id, "delta_units": int(delta_units)}

else:  # ADD_ACTIVITY: a small sub-form for the full activity
    new_id = st.text_input("New activity id", value=next_free_id(activity_names),
                           key=f"add_id_{n}").strip()
    new_name = st.text_input("Name", key=f"add_name_{n}").strip()
    wbs_id = st.selectbox("WBS package", list(wbs_names),
                          format_func=lambda w: f"{w} - {wbs_names[w]}", key=f"add_wbs_{n}")
    duration = st.number_input("Duration (days)", min_value=1, max_value=1000,
                               value=1, step=1, key=f"add_duration_{n}")
    material_cost = st.number_input("Material cost (TRY)", min_value=0.0, value=0.0,
                                    step=1000.0, key=f"add_material_{n}")
    predecessors = st.multiselect("Predecessors (must finish before it starts)",
                                  activity_ids, format_func=show_activity,
                                  key=f"add_pred_{n}")
    successors = st.multiselect("Successors (will now also depend on it)",
                                activity_ids, format_func=show_activity,
                                key=f"add_succ_{n}")
    chosen = st.multiselect("Resources", list(resource_names),
                            format_func=lambda r: f"{r} - {resource_names[r]}",
                            key=f"add_res_{n}")
    assignments = []
    for resource_id in chosen:
        units = st.number_input(f"Units of {resource_names[resource_id]}", min_value=1,
                                max_value=100, value=1, step=1,
                                key=f"add_units_{resource_id}_{n}")
        assignments.append({"resource_id": resource_id, "units": int(units)})

    if new_id == "" or new_name == "":
        problem = "Id and name of the new activity are required"
    elif new_id in activity_names:
        problem = f"Activity {new_id} already exists"
    else:
        candidate = {"op": "ADD_ACTIVITY",
                     "activity": {"id": new_id, "name": new_name, "wbs_id": wbs_id,
                                  "duration": int(duration), "predecessors": predecessors,
                                  "material_cost": material_cost,
                                  "assignments": assignments},
                     "successors": successors}

if st.button("Add operation"):
    if problem:
        st.error(problem)
    else:
        ops.append(candidate)
        st.session_state["form_n"] += 1   # new keys -> empty fields
        st.rerun()


# ---------------------------------------------------------------------------
# Step 3: list of operations with remove buttons
# ---------------------------------------------------------------------------

st.subheader("3. Operations in this request")
if not ops:
    st.info("No operations yet.")
for i, op in enumerate(ops):
    left, right = st.columns([5, 1])
    left.write(f"{i + 1}. {describe(op)}")
    if right.button("Remove", key=f"remove_{i}"):
        ops.pop(i)
        st.rerun()


# ---------------------------------------------------------------------------
# Step 4: analyse
# ---------------------------------------------------------------------------

st.subheader("4. Analyse")
if st.button("Analyse", type="primary"):
    try:
        workflow.set_operations(cr_id, ops)   # validates; ai_suggestion stays None
        workflow.analyse_request(cr_id)       # runs the impact engine
    except ValueError as error:
        st.error(str(error))                  # e.g. "Duration of A13 would become 0"
    else:
        st.session_state["current_cr_id"] = cr_id   # the Impact page reads this key
        st.session_state.pop("draft_cr_id")         # next visit starts a fresh request
        st.session_state["ops"] = []
        st.switch_page("pages/3_Impact.py")
