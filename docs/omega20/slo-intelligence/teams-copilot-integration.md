# SLO ↔ Teams & Copilot Integration

SLO / Error-Budget Intelligence surfaces reliability intelligence, burn-rate
alerts, and PROPOSE-ONLY runbooks to human operators through Microsoft Teams and
GitHub Copilot / M365 Copilot. **Nothing is frozen, silenced, or changed** by
these surfaces — SLO recommends; humans + the gated runbook executor act.

## Teams

SLO posts operational cards to the KoreNet reliability / engineering channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Error budget exhausted | Adaptive Card: SLO, objective, consumed %, and the `RB-SLO-FREEZE-RELEASE-001` confirmation phrase. |
| CRITICAL/fast burn | Card: SLO, window, burn rate, severity, and the `RB-SLO-FREEZE-RELEASE-001` proposal. |
| Burn-rate threshold breach | Card: SLO, window, burn rate, severity, and `RB-SLO-BURN-ALERT-001`. |
| Low remaining budget | Card: SLO, remaining %, review floor, and `RB-SLO-ERRORBUDGET-REVIEW-001`. |

Every card includes the `correlationId` and ratios as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-SLO-FREEZE-RELEASE-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. A release
freeze that touches the production-payment path remains gated; nothing is
agent-liftable.

## Copilot / M365

The `mcp-slo-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `slo_getReport` | Live SLO report from the SLI snapshot. |
| `slo_analyze` | Analyze a supplied SLO snapshot. |
| `slo_errorbudget` | Error-budget status per SLO. |
| `slo_burnrate` | Multi-window burn-rate alerting. |
| `slo_forecast` | Error-budget exhaustion forecast. |

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these
tools for reliability SITREP and release-readiness decision-support. Any agent
adding these tools must declare them in its `.agent.md` in a separate PR with
reviewer sign-off.
