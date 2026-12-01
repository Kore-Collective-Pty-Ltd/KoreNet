# Command Centre Queries (§54)

Read-only operational surfaces over the onboarding estate — the query layer
behind the future portal/command-centre UI. All endpoints are aggregates or
projections over existing MSSQL tables; nothing here mutates state.

## Spec → code map

| Concern | File |
|---|---|
| Aggregation/projection queries (pipeline, SLA, risk, drift, capacity) | `Services/CommandCentreService.cs` (`IScopedService`) |
| REST surface `api/command-centre/*` | `Controllers/CommandCentreController.cs` |
| Supporting views/schema | `sql/035_command_centre.sql` |
| Tests | `UniversalOnboarding.Module.Tests/CommandCentreTests.cs` |

## Surfaces

- **Pipeline funnel** — application counts grouped by kind × state.
- **Throughput/SLA** — time-in-state from `onboarding.state_events`;
  breach flags against seeded SLA thresholds.
- **Risk heatmap** — risk tier × jurisdiction × kind distribution.
- **Drift watch** — open `DRIFT_DETECTED` reports and MTTR from
  resolved reports.
- **Approval backlog** — pending stages per chain, aging by submitted_at.

## Governance

Read-only by construction — the service exposes queries, not commands.
Every endpoint honours tenant scoping where `candidate_tenant_id` is set.
