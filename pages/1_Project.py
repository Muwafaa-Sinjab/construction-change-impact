"""
Read-only Project Baseline Overview Page (SCRUM-1).
Displays baseline WBS, schedule, costs, resource loading, quality checks,
and financial feasibility strictly from the latest stored baseline snapshot
without any editing widgets.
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


def _build_wbs_df(wbs_data) -> pd.DataFrame:
    """Build a DataFrame for WBS items (W0-W6) from snapshot['wbs']."""
    rows = []
    if isinstance(wbs_data, dict):
        for wid, val in wbs_data.items():
            if isinstance(val, dict):
                rows.append(
                    {
                        "WBS ID": val.get("id", wid),
                        "Name": val.get("name", val.get("title", "")),
                    }
                )
            else:
                rows.append({"WBS ID": wid, "Name": str(val)})
    elif isinstance(wbs_data, list):
        for item in wbs_data:
            if isinstance(item, dict):
                rows.append(
                    {
                        "WBS ID": item.get("id", item.get("wbs_id", "")),
                        "Name": item.get("name", item.get("title", "")),
                    }
                )
            else:
                rows.append({"WBS ID": str(item), "Name": ""})
    return pd.DataFrame(rows)


def _build_quality_checks_df(qc_data) -> pd.DataFrame:
    """Build a DataFrame for snapshot['quality_checks'] (ID, Name, Activities)."""
    rows = []
    items = []
    if isinstance(qc_data, dict):
        for qid, val in qc_data.items():
            if isinstance(val, dict):
                entry = {"id": qid, **val}
            else:
                entry = {"id": qid, "name": str(val), "activities": []}
            items.append(entry)
    elif isinstance(qc_data, list):
        items = [x for x in qc_data if isinstance(x, dict)]

    for item in items:
        acts = item.get("activities", item.get("activity_ids", []))
        if isinstance(acts, (list, tuple, set)):
            acts_str = ", ".join(str(a) for a in acts) or "—"
        else:
            acts_str = str(acts) if acts else "—"
        rows.append(
            {
                "ID": item.get("id", ""),
                "Name": item.get("name", ""),
                "Activities": acts_str,
            }
        )
    return pd.DataFrame(rows)


def _build_cash_flow_df(cash_flow, discount_rate: float) -> pd.DataFrame:
    """Build Year 0-5 cash-flow / feasibility DataFrame from snapshot['cash_flow']."""
    if isinstance(cash_flow, list) and cash_flow:
        if isinstance(cash_flow[0], dict):
            rows = []
            for idx, entry in enumerate(cash_flow):
                row = {"Year": entry.get("year", idx)}
                for k, v in entry.items():
                    if k != "year":
                        row[k.replace("_", " ").title()] = v
                rows.append(row)
            return pd.DataFrame(rows)

        rows = []
        cum_pv = 0.0
        for year, cf in enumerate(cash_flow):
            cf_val = float(cf)
            pv = cf_val / ((1.0 + discount_rate) ** year)
            cum_pv += pv
            rows.append(
                {
                    "Year": f"Year {year}",
                    "Cash Flow (TRY)": round(cf_val, 2),
                    "Discounted CF (TRY)": round(pv, 2),
                    "Cumulative PV (TRY)": round(cum_pv, 2),
                }
            )
        return pd.DataFrame(rows)

    if isinstance(cash_flow, dict) and cash_flow:
        rows = []
        cum_pv = 0.0
        for idx, (yr, val) in enumerate(cash_flow.items()):
            if isinstance(val, dict):
                row = {"Year": yr}
                for k, v in val.items():
                    row[k.replace("_", " ").title()] = v
                rows.append(row)
            else:
                cf_val = float(val)
                pv = cf_val / ((1.0 + discount_rate) ** idx)
                cum_pv += pv
                rows.append(
                    {
                        "Year": str(yr),
                        "Cash Flow (TRY)": round(cf_val, 2),
                        "Discounted CF (TRY)": round(pv, 2),
                        "Cumulative PV (TRY)": round(cum_pv, 2),
                    }
                )
        return pd.DataFrame(rows)

    return pd.DataFrame()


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

# --- Header & Read-Only Note ---
project_name = settings.get("project_name", "Construction Project")
st.title(f"Project Baseline — {project_name}")
st.caption(f"Baseline Version: v{version} | Read-Only View")
st.info("Changes are made only through change requests.")

# --- Top Key Metrics ---
finish_day = schedule.get("finish_day", schedule.get("finish", 0))
m1, m2, m3, m4 = st.columns(4)
m1.metric("Baseline Version", f"v{version}")
m2.metric("Finish Day", f"{finish_day} days")
m3.metric("Budget at Completion (BAC)", f"{costs['bac']:,.2f} TRY")
m4.metric("Discount Rate", f"{settings['discount_rate'] * 100:.1f}%")

st.divider()

# --- Financial Feasibility Metrics & Year 0-5 Cash-Flow Table ---
st.subheader("Financial Feasibility")
col_metrics, col_cf = st.columns([1, 1.3])

with col_metrics:
    f1, f2 = st.columns(2)
    f1.metric("Net Present Value (NPV)", f"{finance['npv']:,.2f} TRY")
    f2.metric("Return on Investment (ROI)", f"{finance['roi'] * 100:.2f}%")

    f3, f4 = st.columns(2)
    f3.metric("Benefit-Cost Ratio (B/C)", f"{finance['bc_ratio']:.4f}")
    payback_val = f"{finance['payback']:.2f} yrs" if finance.get("payback") is not None else "N/A"
    f4.metric("Payback Period", payback_val)

    if finance.get("feasible", finance["npv"] >= 0):
        st.success("Baseline financial status: Feasible (NPV >= 0).")
    else:
        st.warning("Baseline financial status: Not feasible (NPV < 0).")

with col_cf:
    st.markdown("**Year 0–5 Cash-Flow & Feasibility Schedule**")
    cf_df = _build_cash_flow_df(snapshot.get("cash_flow", []), settings["discount_rate"])
    st.dataframe(cf_df, width="stretch", hide_index=True)

st.divider()

# --- Work Breakdown Structure (WBS W0-W6) ---
st.subheader("Work Breakdown Structure (WBS)")
wbs_df = _build_wbs_df(snapshot.get("wbs", []))
st.dataframe(wbs_df, width="stretch", hide_index=True)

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

# --- Schedule & Activities (with WBS column) ---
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
    rows.append(row)

st.dataframe(pd.DataFrame(rows), width="stretch", hide_index=True)

st.divider()

# --- Quality Checks ---
st.subheader("Quality Checks")
qc_df = _build_quality_checks_df(snapshot.get("quality_checks", []))
st.dataframe(qc_df, width="stretch", hide_index=True)