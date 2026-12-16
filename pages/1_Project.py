"""
Read-only Project Baseline Overview Page (SCRUM-1).
Displays baseline schedule, costs, resource loading, and financial metrics
strictly from the latest stored baseline snapshot without any editing widgets.
"""

import pandas as pd
import streamlit as st

from core import store
from core.charts import resource_loading_figure
from core.engines.cost import compute_costs
from core.engines.finance import compute_finance
from core.engines.resources import compute_loading
from core.engines.schedule import compute_schedule

# Initialize database and load the latest baseline snapshot (read-only)
store.init_db()
baseline = store.get_latest_baseline()

try:
    st.set_page_config(page_title="Project Baseline", layout="wide")
except Exception:
    pass


def _extract_resource_peaks(loading: dict, snapshot: dict) -> dict[str, int | float]:
    """Extract peak usage per resource regardless of loading dictionary layout."""
    if not isinstance(loading, dict):
        return {}

    for key in ("peaks", "peak"):
        if isinstance(loading.get(key), dict):
            return loading[key]

    source = loading
    for container_key in ("daily", "by_resource", "usage", "resources"):
        if isinstance(loading.get(container_key), dict):
            source = loading[container_key]
            break

    resource_ids = [
        r["id"] for r in snapshot.get("resources", []) if isinstance(r, dict) and "id" in r
    ]
    if not resource_ids:
        resource_ids = [k for k in source.keys() if str(k).startswith("R")]

    peaks: dict[str, int | float] = {}
    for rid in resource_ids:
        series = source.get(rid)
        if isinstance(series, list) and series:
            peaks[rid] = max(series)
        elif isinstance(series, dict) and series:
            peaks[rid] = max(series.values())
    return peaks


if not baseline or "snapshot" not in baseline:
    st.error("No baseline found in the database.")
    st.stop()

version = baseline.get("version", 1)
snapshot = baseline["snapshot"]
settings = snapshot.get("settings", {})

# Run contract engines (read-only)
schedule = compute_schedule(snapshot)
costs = compute_costs(snapshot)
loading = compute_loading(snapshot, schedule)
finance = compute_finance(
    costs["bac"],
    snapshot["cash_flow"],
    settings["discount_rate"],
)

# --- Header ---
project_name = settings.get("project_name", "Construction Project")
st.title(f"Project Baseline — {project_name}")
st.caption(f"Baseline Version: v{version} | Read-Only View")

# --- Top Key Metrics ---
finish_day = schedule.get("finish_day", schedule.get("finish", 0))
m1, m2, m3, m4 = st.columns(4)
m1.metric("Baseline Version", f"v{version}")
m2.metric("Finish Day", f"{finish_day} days")
m3.metric("Budget at Completion (BAC)", f"{costs['bac']:,.2f} TRY")
m4.metric("Discount Rate", f"{settings['discount_rate'] * 100:.1f}%")

st.divider()

# --- Financial Feasibility Metrics ---
st.subheader("Financial Feasibility")
f1, f2, f3, f4 = st.columns(4)
f1.metric("Net Present Value (NPV)", f"{finance['npv']:,.2f} TRY")
f2.metric("Return on Investment (ROI)", f"{finance['roi'] * 100:.2f}%")
f3.metric("Benefit-Cost Ratio (B/C)", f"{finance['bc_ratio']:.4f}")
payback_val = f"{finance['payback']:.2f} yrs" if finance.get("payback") is not None else "N/A"
f4.metric("Payback Period", payback_val)

if finance.get("feasible", finance["npv"] >= 0):
    st.success("Baseline financial status: Feasible (NPV >= 0).")
else:
    st.warning("Baseline financial status: Not feasible (NPV < 0).")

st.divider()

# --- Resource Loading Peaks & Chart ---
st.subheader("Resource Loading")
peaks = _extract_resource_peaks(loading, snapshot)
if peaks:
    resource_names = {
        r["id"]: r.get("name", r["id"])
        for r in snapshot.get("resources", [])
        if isinstance(r, dict) and "id" in r
    }
    peak_cols = st.columns(len(peaks))
    for col, (rid, peak_val) in zip(peak_cols, peaks.items()):
        label = f"{rid} ({resource_names[rid]})" if rid in resource_names else rid
        col.metric(f"Peak — {label}", f"{peak_val}")

st.plotly_chart(resource_loading_figure(loading, snapshot), width="stretch")

st.divider()

# --- Schedule & Critical Path ---
st.subheader("Baseline Schedule & Activities")
critical_path_str = " → ".join(schedule.get("critical_path", []))
st.info(f"**Critical Path:** {critical_path_str}")

sched_activities = schedule.get("activities", {})
activity_costs = costs.get("activities", {}) if isinstance(costs.get("activities"), dict) else {}

rows = []
for act in snapshot.get("activities", []):
    aid = act["id"]
    s_info = sched_activities.get(aid, {})
    preds = ", ".join(act.get("predecessors", [])) or "—"
    is_crit = s_info.get("critical", s_info.get("is_critical", False))
    row = {
        "ID": aid,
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
    rows.append(row)

st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)
