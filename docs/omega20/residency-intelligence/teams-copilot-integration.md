# RES ↔ Teams & Copilot Integration

Data Residency & Sovereignty Intelligence surfaces residency posture,
cross-border warnings, sovereignty violations, and PROPOSE-ONLY runbooks to human
operators through Microsoft Teams and GitHub Copilot / M365 Copilot. **Nothing is
relocated, blocked, or repinned** by these surfaces — RES recommends; humans + the
gated runbook executor act.

## Teams

RES posts operational cards to the KoreNet platform / compliance channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Sovereignty violation | Adaptive Card: store, dataset, data class, region vs home jurisdiction, and the `RB-RES-RELOCATE-DATASTORE-001` confirmation phrase. |
| Store region non-conformant | Card: store, dataset, region, allowed regions, and the `RB-RES-RELOCATE-DATASTORE-001` proposal. |
| Replication drift | Card: store, replica regions, allowed replication set, and `RB-RES-PIN-REPLICATION-REGION-001`. |
| Cross-border disallowed | Card: flow, source/dest jurisdiction, regulated flag, and `RB-RES-BLOCK-CROSSBORDER-FLOW-001`. |
| Missing residency policy | Card: dataset, and `RB-RES-RESIDENCY-REVIEW-001`. |

Every card includes the `correlationId` and scores as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-RES-RELOCATE-DATASTORE-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Any
change that touches the production-payment path remains gated; nothing is
agent-liftable.

## Copilot / M365

The `mcp-residency-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `residencyIntel_getReport` | Live residency report from the inventory snapshot. |
| `residencyIntel_analyze` | Analyze a supplied residency snapshot. |
| `residencyIntel_crossBorder` | Cross-border flow disposition for supplied flows. |
| `residencyIntel_violations` | Sovereignty violations for supplied stores. |

Authorized operational-intelligence + compliance agents (Sovereign Cloud, Copilot
Prime, The Commander, The Oracle, MASS, Inspector Gadget, The Scribe, The Jurist,
The Dominatrix, KoreNet Fleet Intel, Autonomous Operator) may consume these tools
for residency SITREP and sovereignty decision-support. Any agent adding these
tools must declare them in its `.agent.md` in a separate PR with reviewer
sign-off.
