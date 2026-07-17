# CAP ↔ Teams & Copilot Integration

Data Quality Intelligence surfaces data-quality posture, staleness warnings,
and PROPOSE-ONLY runbooks to human operators through Microsoft Teams and GitHub
Copilot / M365 Copilot. **Nothing is scaled, retuned, or resized** by these
surfaces — CAP recommends; humans + the gated runbook executor act.

## Teams

CAP posts operational cards to the KoreNet platform / SRE channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Node pool saturated | Adaptive Card: pool, CPU/mem staleness, recommended node count, and the `RB-DQ-REFRESH-DATASET-001` confirmation phrase. |
| Saturation forecast | Card: pool, days-to-ceiling, growth rate, and the pre-emptive `RB-DQ-REFRESH-DATASET-001` proposal. |
| Under-utilised pool | Card: pool, staleness, recommended node count, and `RB-DQ-DEDUPE-DATASET-001`. |
| null-rate mis-sized | Card: workload, current vs recommended min/max, and `RB-DQ-BACKFILL-NULLS-001`. |
| Over/under-provisioned dataset | Card: workload, utilisation, state, and `RB-DQ-SCHEMA-RECONCILE-001`. |

Every card includes the `correlationId` and ratios as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-DQ-REFRESH-DATASET-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Scaling
that touches the production-payment path remains gated; nothing is
agent-liftable.

## Copilot / M365

The `mcp-data-quality-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `cap_getReport` | Live data-quality report from the metrics snapshot. |
| `cap_analyze` | Analyze a supplied data-quality snapshot. |
| `cap_freshness` | Workload freshness (over/under-provisioning). |
| `cap_hpa` | null-rate min/max sizing recommendations. |
| `cap_nodepools` | Node-pool staleness status + forecast. |

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these
tools for data-quality SITREP and scaling decision-support. Any agent adding these
tools must declare them in its `.agent.md` in a separate PR with reviewer
sign-off.
