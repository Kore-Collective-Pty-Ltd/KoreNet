# FIN ↔ Teams & Copilot Integration

Platform FinOps Intelligence surfaces cost intelligence, savings opportunities,
and PROPOSE-ONLY runbooks to human operators through Microsoft Teams and GitHub
Copilot / M365 Copilot. **Nothing is resized, deallocated, or purchased** by
these surfaces — FIN recommends; humans + the gated runbook executor act.

## Teams

FIN posts operational cards to the KoreNet FinOps / engineering channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Budget breach forecast | Adaptive Card: scope, spend-to-date, end-of-month forecast, and the `RB-FINOPS-BUDGET-ALERT-001` confirmation phrase. |
| CRITICAL/HIGH cost anomaly | Card: service, expected vs actual, deviation ratio, severity. |
| Rightsizing opportunity | Card: resource, current SKU, est monthly saving, and the `RB-FINOPS-RIGHTSIZE-001` proposal. |
| Idle resource | Card: resource, idle fraction, est monthly waste, and `RB-FINOPS-DEALLOCATE-IDLE-001`. |
| Commitment gap | Card: coverage %, on-demand spend, recommended commitment, `RB-FINOPS-COMMITMENT-PURCHASE-001`. |

Every card includes the `correlationId` and exact money as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-FINOPS-RIGHTSIZE-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Cost
actions that touch production-payment-path infrastructure remain gated; nothing
is agent-liftable.

## Copilot / M365

The `mcp-finops-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `fin_getReport` | Live FinOps report from the cost snapshot. |
| `fin_analyze` | Analyze a supplied FinOps snapshot. |
| `fin_rightsizing` | Rightsizing recommendations. |
| `fin_anomalies` | Cost-anomaly detection. |
| `fin_budgets` | Budget breach forecast. |
| `fin_commitments` | Commitment-coverage gaps. |

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator) may consume these tools for
cost SITREP and decision-support. Any agent adding these tools must declare them
in its `.agent.md` in a separate PR with reviewer sign-off.
