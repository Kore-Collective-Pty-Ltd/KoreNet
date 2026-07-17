# DQ ↔ Teams & Copilot Integration

Data Quality Intelligence surfaces quality posture, anomaly warnings, and
PROPOSE-ONLY runbooks to human operators through Microsoft Teams and GitHub
Copilot / M365 Copilot. **Nothing is quarantined, re-ingested, or schema-changed**
by these surfaces — DQ recommends; humans + the gated runbook executor act.

## Teams

DQ posts operational cards to the KoreNet data-platform channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Stale dataset | Adaptive Card: dataset, age vs SLA, staleness ratio, and the `RB-DQ-FRESHNESS-ALERT-001` confirmation phrase. |
| Incomplete dataset | Card: dataset, observed vs expected rows, and `RB-DQ-COMPLETENESS-ALERT-001`. |
| Schema drift | Card: dataset.column, expected vs actual dtype, and `RB-DQ-SCHEMA-DRIFT-ALERT-001`. |
| Severe null/dup anomaly | Card: dataset, column, state, severity, and `RB-DQ-QUARANTINE-DATASET-001`. |

Every card includes the `correlationId` and ratios as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-DQ-QUARANTINE-DATASET-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate.
Quarantine that touches a production-payment-path dataset remains gated; nothing
is agent-liftable.

## Copilot / M365

The `mcp-data-quality-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `dq_getReport` | Live data-quality report from the profile snapshot. |
| `dq_analyze` | Analyze a supplied data-quality snapshot. |
| `dq_freshness` | Dataset freshness (age vs SLA). |
| `dq_completeness` | Dataset completeness (rows vs expected). |
| `dq_columns` | Column quality (null/dup anomalies) + schema drift. |

Authorized operational-intelligence + data-platform agents (Sovereign Cloud,
Copilot Prime, The Oracle, LiVinci Codex, MASS, Inspector Gadget, The Scribe,
KoreNet Fleet Intel, The Tart, Autonomous Operator) may consume these tools for
data-quality SITREP and remediation decision-support. Any agent adding these
tools must declare them in its `.agent.md` in a separate PR with reviewer
sign-off.
