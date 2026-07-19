# CCI ↔ Teams & Copilot Integration

The Cross-Agent Collective Intelligence service surfaces fleet consensus,
recommendations, and PROPOSE-ONLY runbooks to human operators through Microsoft
Teams and GitHub Copilot / M365 Copilot. **Nothing is executed** by these
surfaces — CCI recommends; humans + the gated runbook executor act.

## Teams

CCI posts operational cards to the KoreNet Compliance & Operations channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Non-decisive consensus | Adaptive Card summarising topic, quorum, consensus strength, dissenting agents, and the `RB-COLLECTIVE-ESCALATE-001` confirmation phrase. |
| Capability route ready | Card listing ranked agents and the `RB-CAPABILITY-ASSIGN-001` proposal. |
| Low collective confidence (sustained) | Warning card linking the observability dashboard. |

Every card includes the `correlationId` so operators can reconcile with the bus
event and the persisted report.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-COLLECTIVE-ESCALATE-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate.

## Copilot / M365

The `mcp-collective-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `cci_getReport` | Live fleet collective report. |
| `cci_analyze` | Analyze a supplied snapshot. |
| `cci_consensus` | Consensus for one proposal. |
| `cci_cluster` | Insight clusters. |
| `cci_route` | Capability routing. |

Authorized operational-intelligence agents (Sovereign Cloud, KoreNet Prime, The
Commander, The Oracle, MASS, Inspector Gadget, The Scribe, KoreNet Fleet Intel,
Autonomous Operator) may consume these tools for SITREP and decision-support.
Any agent adding these tools must declare them in its `.agent.md` in a separate
PR with reviewer sign-off.
