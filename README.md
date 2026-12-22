# construction-change-impact
Construction project management &amp; change impact analysis system – SENG 330 (Prime Software)

The app shows how a proposed change affects a construction project's schedule, cost, financial feasibility, resources and quality checks, before the project manager approves or rejects it.

## Pages

| Page | What it does |
|---|---|
| **Project** | Read-only view of the current baseline: schedule, critical path, Gantt chart, costs, resource loading, financial feasibility and quality checks |
| **New Change** | Create a change request and add operations: change a duration, a material cost or a resource, or add an activity |
| **Impact** | Compare the project before and after the change, see the warning signal and client summary, then approve or reject |
| **History** | All baseline versions and the log of change requests with their decisions |

![Project page](docs/images/project.png)

## How a change request works

1. Create the request on **New Change**, add at least one operation and click **Analyse**.
2. Review the result on **Impact**. The warning signal is green, yellow or red.
3. Approve or reject it. Both need a name and a reason.
4. Approving saves a new baseline version. Earlier versions are never modified.

When a request is approved, other analysed requests are marked `NEEDS_REANALYSIS`, because their numbers were calculated on an older baseline.

### Example: marble instead of ceramic in the lobby

This change adds 85,000 TRY of material cost and 3 days to activity A13 in the sample project.

| Metric | Before | After |
|---|---|---|
| Project finish | Day 223 | Day 226 |
| Budget at completion | 10,000,000 TRY | 10,101,200 TRY |
| Delay cost | 0 TRY | 12,000 TRY |
| NPV | 614,202.95 TRY | 501,002.95 TRY |

The warning signal is yellow because of the 3-day delay, and the floor levelness check (Q6) is flagged for re-inspection.

![Impact page](docs/images/impact.png)

## How to run

```bash
pip install -r requirements.txt
python -m streamlit run app.py
```

The app opens in the browser at http://localhost:8501.

The AI suggestion is optional: without a `.env` file, the app works normally and you select activities manually. To turn it on, copy `.env.example` to `.env` and fill in `AI_API_KEY` and `AI_MODEL`. Never commit the `.env` file.

To start from a clean sample project, delete the database first: `rm -f data/app.db`

## Tests

```bash
python -m pytest
```
