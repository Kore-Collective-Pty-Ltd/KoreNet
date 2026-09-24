# ASF ↔ Teams & Copilot Integration

The Autonomous Software Factory surfaces delivery health, DORA metrics, and
PROPOSE-ONLY runbooks to human engineers through Microsoft Teams and GitHub
Copilot / M365 Copilot. **Nothing is merged, deployed, or triggered** by these
surfaces — ASF recommends; humans + the gated runbook executor act.

## Teams

ASF posts operational cards to the KoreNet engineering channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Failing pipeline (flaky implicated) | Adaptive Card with pipeline name, success rate, implicated flaky tests, and the `RB-PIPELINE-RETRY-001` confirmation phrase. |
| CRITICAL PR risk | Card with PR number, risk score, factor breakdown, and the `RB-PR-BLOCK-001` proposal. |
| Deployment ready | Card proposing `RB-DEPLOY-PROMOTE-001`. |
| Failed deployment | Card proposing `RB-ROLLBACK-RECOMMEND-001`. |
| DORA band drop | Weekly digest card with the four DORA metrics and trend. |

Every card includes the `correlationId` for reconciliation with the bus event
and the persisted report.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the engineer must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-DEPLOY-PROMOTE-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Per the
tiered-authority policy, production-payment-adjacent promotion remains
non-agent-liftable.

## Copilot / M365

The `mcp-software-factory-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `asf_getReport` | Live delivery factory report. |
| `asf_analyze` | Analyze a supplied delivery snapshot. |
| `asf_pipelines` | Pipeline health scoring. |
| `asf_flaky` | Flaky-test detection. |
| `asf_prRisk` | PR risk scoring. |
| `asf_dora` | DORA metrics. |

Authorized engineering + operational-intelligence agents (Sovereign Cloud,
KoreNet Prime, Bob The Builder, Bryan Fury, The Commander, MASS, Inspector
Gadget, The Scribe, KoreNet Fleet Intel, Autonomous Operator) may consume these
tools for delivery SITREP and decision-support. Any agent adding these tools
must declare them in its `.agent.md` in a separate PR with reviewer sign-off.
