# OBS ↔ Teams & Copilot Integration

Observability Coverage Intelligence (OBS) surfaces coverage intelligence,
alerting-blindspot warnings, and PROPOSE-ONLY runbooks to human operators through
Microsoft Teams and GitHub Copilot / M365 Copilot. **Nothing is instrumented,
paged, or changed** by these surfaces — OBS recommends; humans + the gated runbook
executor act.

## Teams

OBS posts operational cards to the KoreNet observability / engineering channel via
`msgraph_postTeamsMessage` (alerts only). Cards render fields from the real
`CoverageReport` / `CoverageGap` shape:

| Trigger | Card |
|---|---|
| Missing tracing pillar | Adaptive Card: `entityName`, `tier`, `coverageScore`, `status`, and the `RB-OBS-ADD-TRACING-001` confirmation phrase. |
| Missing logs pillar | Card: `entityName`, `coverageScore`, and the `RB-OBS-BACKFILL-LOGS-001` proposal. |
| Alerting blindspot | Card: `entityName`, `sloLinked`, severity, and `RB-OBS-ADD-ALERT-RULE-001`. |
| Dashboard gap | Card: `entityName`, severity, and `RB-OBS-ADD-DASHBOARD-001`. |
| Report summary | Card: `entityCount`, `allEntitiesCovered`, `failingCount`, `gapCount`, `proposalCount`. |

Every card includes the `correlationId` and renders `coverageScore` as a decimal
string.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-OBS-ADD-ALERT-RULE-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Nothing is
agent-liftable.

## Copilot / M365

The `mcp-obs-coverage-intelligence-server` exposes read-only tools to Copilot.
Example prompts: *"Which tier-1 services have no distributed tracing?"*, *"Show me
the alerting blindspots for services linked to an SLO"*, *"What coverage gaps
should we remediate next, and what runbook do I confirm?"*, *"Is every entity fully
covered right now?"*

| Tool | Purpose |
|---|---|
| `obs.getReport` | Live coverage report from the observability-inventory snapshot. |
| `obs.analyze` | Analyze a supplied observability inventory. |
| `obs.entities` | Per-entity coverage (scores, pillars, status). |
| `obs.gaps` | Coverage gaps + propose-only remediation runbooks. |

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these tools
for observability-coverage SITREP and instrumentation decision-support. Any agent
adding these tools must declare them in its `.agent.md` in a separate PR with
reviewer sign-off.
