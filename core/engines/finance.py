"""
Finance engine - SCRUM-11 / US-04

Builds the discounted cash-flow table (years 0..5) and calculates:
  NPV, ROI, B/C ratio, payback period and feasibility.

Important: this file never modifies its inputs, it only reads from them.
"""


def compute_finance(development_cost, cash_flow, discount_rate):
    """Return the finance table and the main indicators."""

    # ---- 1) Build the table, one row per year ----------------------------
    # Year 0 holds the development cost (no income, no recurring cost).
    rows = [{"year": 0, "development": development_cost,
             "recurring": 0.0, "income": 0.0}]

    # Years 1..5 come from the cash_flow list (sorted by year to be safe).
    for item in sorted(cash_flow, key=lambda x: x["year"]):
        rows.append({"year": item["year"], "development": 0.0,
                     "recurring": item["recurring_cost"],
                     "income": item["income"]})

    table = []
    cumulative = 0.0
    total_pv_income = 0.0
    total_pv_expenses = 0.0

    for row in rows:
        t = row["year"]
        discount_factor = 1 / (1 + discount_rate) ** t          # DF_t
        pv_income = row["income"] * discount_factor              # PV income_t
        pv_expenses = (row["development"] + row["recurring"]) * discount_factor
        difference = pv_income - pv_expenses                     # per-year result
        cumulative += difference                                 # running sum

        total_pv_income += pv_income
        total_pv_expenses += pv_expenses

        table.append({
            "year": t,
            "development": float(row["development"]),
            "recurring": float(row["recurring"]),
            "income": float(row["income"]),
            "discount_factor": discount_factor,
            "pv_income": pv_income,
            "pv_expenses": pv_expenses,
            "difference": difference,
            "cumulative": cumulative,
        })

    # ---- 2) Main indicators ------------------------------------------------
    npv = total_pv_income - total_pv_expenses     # same as the sum of differences

    # ROI and B/C are "undefined" (None) when there are no expenses at all.
    if total_pv_expenses == 0:
        roi = None
        bc_ratio = None
    else:
        roi = (total_pv_income - total_pv_expenses) / total_pv_expenses
        bc_ratio = total_pv_income / total_pv_expenses

    payback, payback_text, payback_warning = _compute_payback(table)

    return {
        "table": table,
        "npv": npv,
        "roi": roi,
        "bc_ratio": bc_ratio,
        "payback": payback,
        "payback_text": payback_text,
        "payback_warning": payback_warning,
        "feasible": npv >= 0,
    }


def _compute_payback(table):
    """Payback period on the cumulative discounted difference.

    Returns (payback, text, warning).
    """
    # Case a: nothing to recover from the start -> payback is 0.
    if table[0]["cumulative"] >= 0:
        return 0.0, "0.00 years", None

    # Find the first year where the cumulative position crosses from < 0 to >= 0.
    for i in range(1, len(table)):
        previous = table[i - 1]["cumulative"]
        current = table[i]
        if previous < 0 <= current["cumulative"]:
            # (t - 1) + |cumulative_(t-1)| / difference_t
            payback = (current["year"] - 1) + abs(previous) / current["difference"]

            # Warn if the cumulative position falls below 0 again later.
            warning = None
            for later in table[i + 1:]:
                if later["cumulative"] < 0:
                    warning = (f"Cumulative position turns negative again "
                               f"in Year {later['year']}")
                    break
            return payback, f"{payback:.2f} years", warning

    # Case c: never recovered.
    return None, "Not recovered within 5 years", None