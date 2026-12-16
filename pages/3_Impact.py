"""
SCRUM-25: Impact Report Page

Displays the calculated impact of a change request.
Allows the project manager to approve or reject it.
"""

import streamlit as st
import pandas as pd

from core import store, workflow, summary


NOT_RECOVERED = "Not recovered within 5 years"


# 1. Initialize database
store.init_db()


# 2. Page title
st.title("Construction Change Impact Report")

st.write(
    "Review the impact of a proposed change "
    "before approving or rejecting it."
)

# Show the message saved before st.rerun()
if "flash" in st.session_state:
    st.success(st.session_state.pop("flash"))

st.divider()


# 3. Select Change Request
requests = store.list_change_requests()

if not requests:
    st.info("No change requests are available yet.")
    st.stop()

request_ids = [request["id"] for request in requests]

# pre-select the request saved in the session, if it still exists
current_cr_id = st.session_state.get("current_cr_id")

if current_cr_id not in request_ids:
    if current_cr_id:
        st.warning(f"Change request {current_cr_id} was not found.")
    current_cr_id = request_ids[0]
    st.session_state["current_cr_id"] = current_cr_id


def select_request():
    # remember the user's new choice
    st.session_state["current_cr_id"] = st.session_state["cr_selector"]


st.session_state["cr_selector"] = current_cr_id

st.selectbox(
    "Select a Change Request",
    request_ids,
    key="cr_selector",
    on_change=select_request
)

cr = store.get_change_request(current_cr_id)

if cr is None:
    st.error("Change request not found.")
    st.stop()


# 4. Change Request Information
st.header("Change Request Information")

col1, col2 = st.columns(2)

with col1:
    st.write("**Request ID:**", cr["id"])
    st.write("**Title:**", cr["title"])

with col2:
    st.write("**Status:**", cr["status"])
    st.write(
        "**Analysed on version:**",
        cr.get("analysed_on_version", "N/A")
    )

st.write("**Description:**", cr["description"])

st.divider()


# 5. Re-analysis when required
if cr["status"] == "NEEDS_REANALYSIS":

    st.warning(
        "This analysis is outdated. "
        "Please re-analyse this request."
    )

    if st.button("Re-analyse"):

        try:
            workflow.analyse_request(current_cr_id)
            st.session_state["flash"] = "Analysis completed."
            st.rerun()

        except ValueError as error:
            st.error(str(error))

    st.stop()


# 6. Check impact
impact = cr.get("impact")

if impact is None:
    st.info("This request has not been analysed yet.")
    st.stop()


# 7. Formatting helpers
def format_money(value):
    if value is None:
        return "N/A"

    return f"{value:,.2f} TRY"


def format_metric(value, key):

    if value is None:
        return "N/A"

    if key == "roi":
        return f"{value * 100:.1f}%"

    if key == "payback":
        return f"{value:.2f} years"

    if key == "bc_ratio":
        return f"{value:.4f}"

    if key in ("finish_day", "overallocated_days"):
        return str(value)

    return format_money(value)


def format_before_after(value, key):
    # a missing payback means the money is never recovered
    if key == "payback" and value is None:
        return NOT_RECOVERED

    return format_metric(value, key)


# 8. Impact Metrics
st.header("Impact Metrics")

metrics_rows = []

for metric in impact["metrics"]:

    key = metric["key"]

    metrics_rows.append({
        "Metric": metric["label"],
        "Before": format_before_after(metric["before"], key),
        "After": format_before_after(metric["after"], key),
        "Difference": format_metric(metric["difference"], key),
        "Calculation Rule": metric["rule"]
    })

st.dataframe(
    pd.DataFrame(metrics_rows),
    width="stretch",
    hide_index=True
)


# 9. Financial Feasibility
st.header("Financial Feasibility")


def display_finance(finance, heading):

    st.subheader(heading)

    st.metric("NPV", format_money(finance["npv"]))

    roi = finance["roi"]
    st.metric(
        "ROI",
        f"{roi * 100:.1f}%" if roi is not None else "N/A"
    )

    bc = finance["bc_ratio"]
    st.metric(
        "B/C Ratio",
        f"{bc:.4f}" if bc is not None else "N/A"
    )

    payback = finance["payback"]
    st.metric(
        "Payback",
        f"{payback:.2f} years"
        if payback is not None
        else NOT_RECOVERED
    )

    rows = []

    for row in finance["table"]:

        rows.append({
            "Year": row["year"],
            "Development": format_money(row["development"]),
            "Recurring": format_money(row["recurring"]),
            "Income": format_money(row["income"]),
            "Discount Factor": f"{row['discount_factor']:.4f}",
            "PV Income": format_money(row["pv_income"]),
            "PV Expenses": format_money(row["pv_expenses"]),
            "Difference": format_money(row["difference"]),
            "Cumulative": format_money(row["cumulative"])
        })


    st.dataframe(
        pd.DataFrame(rows),
        width="stretch",
        hide_index=True
    )


col1, col2 = st.columns(2)

with col1:
    display_finance(
        impact["finance_before"],
        "Before Change"
    )

with col2:
    display_finance(
        impact["finance_after"],
        "After Change"
    )


st.divider()


# 10. Critical Path
st.header("Critical Path Comparison")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Before Change")
    st.write(" → ".join(impact["critical_path_before"]))
    st.write(f"Project finish: Day {impact['finish_before']}")

with col2:
    st.subheader("After Change")
    st.write(" → ".join(impact["critical_path_after"]))
    st.write(f"Project finish: Day {impact['finish_after']}")


st.divider()


# 11. Resource Over-allocations
st.header("Resource Over-allocations")

col1, col2 = st.columns(2)

with col1:
    st.subheader("Before Change")

    if impact["overallocations_before"]:
        st.dataframe(
            pd.DataFrame(impact["overallocations_before"]),
            width="stretch",
            hide_index=True
        )
    else:
        st.success("No over-allocations.")

with col2:
    st.subheader("After Change")

    if impact["overallocations_after"]:
        st.dataframe(
            pd.DataFrame(impact["overallocations_after"]),
            width="stretch",
            hide_index=True
        )
    else:
        st.success("No over-allocations.")


st.divider()


# 12. Quality Flags
st.header("Quality Re-inspection Flags")

if impact["quality_flags"]:

    for flag in impact["quality_flags"]:
        st.warning(
            f"{flag['id']} - {flag['name']}: "
            "Re-inspection required."
        )

else:
    st.success("No additional quality inspections required.")


st.divider()


# 13. Warning Signal
st.header("Project Warning Signal")

warning = impact["warning"]

if warning["level"] == "GREEN":
    st.success("GREEN - Low project impact.")

elif warning["level"] == "YELLOW":
    st.warning("YELLOW - Project requires attention.")

elif warning["level"] == "RED":
    st.error("RED - High project impact.")

st.write("**Reasons:**")

if warning["reasons"]:

    for reason in warning["reasons"]:
        st.write(f"- {reason}")

else:
    st.write("No warning reasons.")

if warning["needs_client_approval"]:
    st.warning("Needs client approval.")


st.divider()


# 14. Client Summary
st.header("Client Summary")

client_summary = summary.build_client_summary(
    cr["title"],
    impact
)

st.markdown(client_summary)


st.divider()


# 15. Approve or Reject
st.header("Change Request Decision")

if cr["status"] == "ANALYSED":

    # one key per request, so typed text never moves to another request
    decided_by = st.text_input(
        "Decided by (required)",
        key=f"decided_by_{current_cr_id}"
    )
    decision_note = st.text_area(
        "Decision note (required)",
        key=f"note_{current_cr_id}"
    )

    col1, col2 = st.columns(2)

    with col1:

        if st.button("Approve Change", type="primary"):

            try:
                new_version = workflow.approve_request(
                    current_cr_id,
                    decided_by,
                    decision_note
                )

                st.session_state["flash"] = (
                    f"Change approved. "
                    f"New baseline version: v{new_version}"
                )

                st.rerun()

            except ValueError as error:
                st.error(str(error))

    with col2:

        if st.button("Reject Change"):

            try:
                workflow.reject_request(
                    current_cr_id,
                    decided_by,
                    decision_note
                )

                st.session_state["flash"] = "Change request rejected."
                st.rerun()

            except ValueError as error:
                st.error(str(error))

else:

    st.info(
        f"Decision actions are unavailable. "
        f"Current status: {cr['status']}"
    )
