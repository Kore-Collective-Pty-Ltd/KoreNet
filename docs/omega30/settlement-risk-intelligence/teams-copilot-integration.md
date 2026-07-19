# SETRISK ↔ Teams & Copilot Integration

Settlement & Payment Risk Intelligence surfaces settlement-risk posture,
Herstatt/CLS/fail warnings, and PROPOSE-ONLY runbooks to human operators through
Microsoft Teams and GitHub Copilot / M365 Copilot. **Nothing is settled, routed,
or held** by these surfaces — SETRISK recommends; humans + the gated runbook
executor act.

## Teams

SETRISK posts operational cards to the KoreNet settlement/treasury channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Herstatt exposure | Adaptive Card: counterparty, reference, sold currency + principal at risk, timing gap, and the `RB-SETRISK-MITIGATE-HERSTATT-001` confirmation phrase. |
| CLS gap | Card: currency pair, counterparty, and the `RB-SETRISK-ROUTE-CLS-001` proposal. |
| HIGH fail forecast | Card: reference, hours-to-cutoff, confirmation state, and `RB-SETRISK-ESCALATE-FAILRISK-001`. |
| Confirmation chase | Card: reference, hours-to-cutoff, and `RB-SETRISK-CHASE-CONFIRMATION-001`. |

Every card includes the `correlationId` and exposures as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-SETRISK-MITIGATE-HERSTATT-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate.
Settlement that touches the production-payment path remains gated; nothing is
agent-liftable.

## Copilot / M365

The `mcp-settlement-risk-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `setrisk_getReport` | Live settlement-risk report from the settlement snapshot. |
| `setrisk_analyze` | Analyze a supplied settlement snapshot. |
| `setrisk_obligations` | Per-obligation risk detail (Herstatt exposure, CLS gap, fail bucket). |

Authorized operational-intelligence + settlement agents (Sovereign Cloud, Copilot
Prime, The Commander, The Oracle, MASS, Inspector Gadget, The Scribe, KoreNet
Fleet Intel, Admiral Togo, Lord Vader, Autonomous Operator) may consume these
tools for settlement-risk SITREP and decision-support. Any agent adding these
tools must declare them in its `.agent.md` in a separate PR with reviewer
sign-off.
