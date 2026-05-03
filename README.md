# Probe Templates

Reusable probe templates for the BumbleFlux v3 orchestration loop.

A **probe** is a short, scripted verification run that an agent kicks off
against a target project to prove a specific contract still holds end-to-end.
Probe runs are recorded in `cross_project_runs` (with `agent_id` containing
`probe`) and feed the layer-3 KPI `idea_to_live_probes` plus the median
`idea_to_live_minutes`.

## When to use which template

| Template            | Verifies                                                  | Frequency       |
|---------------------|-----------------------------------------------------------|-----------------|
| `http-health/`      | An HTTP endpoint returns the expected status & JSON shape | Every 15-30 min |
| `e2e-browser/`      | A scripted user flow completes in a real browser          | Hourly / daily  |
| `deploy-smoke/`     | A post-deploy DB / API contract still holds               | After each push |

## How probes are run

1. Copy the template folder into the target project under `probes/<name>/`.
2. Edit the config YAML for the project's URLs / selectors / queries.
3. Schedule the probe via the daily-cycle scheduler (or run on-demand).
4. The probe records start + finish to `cross_project_runs` so the
   aggregator picks it up.

## Conventions

- Probes are **idempotent**: running them twice in a row yields the same
  outcome, no side effects.
- Probes are **self-contained**: no shared state with the target project
  beyond what the config file exposes.
- Probes report `started_at`, `finished_at`, `summary`, and a per-step
  status list as JSON in `cross_project_runs.summary`.
- A probe failure is **not** a project incident on its own. The
  `idea_to_live_probes` KPI counts attempts, not successes; failure
  signals belong in `escalations` or `cost_alerts`.

## Reporting outcomes

All three templates include a thin helper (`probe_record.py`) that POSTs
the run to `/api/orchestration/cross_project_runs` (or writes directly
via the `db` module when run inside the agent container). Override the
record sink with `BF_PROBE_RECORD_URL` if a project wants to ship its
own collector.
