# CARB ↔ Teams & Copilot Integration

Carbon / Sustainability Intelligence surfaces carbon posture, high-footprint
warnings, and PROPOSE-ONLY runbooks to human operators through Microsoft Teams
and GitHub Copilot / M365 Copilot. **Nothing is migrated, resized, or
rescheduled** by these surfaces — CARB recommends; humans + the gated runbook
executor act.

## Teams

CARB posts operational cards to the KoreNet platform / sustainability channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Relocation opportunity | Adaptive Card: workload, current vs greener region, kgCO2e saved, and the `RB-CARBON-RESCHEDULE-REGION-001` confirmation phrase. |
| High-footprint workload | Card: workload, kgCO2e, severity, and `RB-CARBON-RIGHTSIZE-001`. |
| Fleet review | Card: total kgCO2e vs review threshold and `RB-CARBON-REVIEW-001`. |

Every card includes the `correlationId` and emissions as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-CARBON-RESCHEDULE-REGION-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate.
Relocation/rightsize that touches a production-payment-path workload remains
gated; nothing is agent-liftable.

## Copilot / M365

The `mcp-carbon-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `carb_getReport` | Live carbon report from the telemetry snapshot. |
| `carb_analyze` | Analyze a supplied carbon snapshot. |
| `carb_footprint` | Per-workload energy + kgCO2e footprint. |
| `carb_recommendations` | Carbon-aware region relocation recommendations. |

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator) may consume these tools for
sustainability SITREP and carbon-aware scheduling decision-support. Any agent
adding these tools must declare them in its `.agent.md` in a separate PR with
reviewer sign-off.
