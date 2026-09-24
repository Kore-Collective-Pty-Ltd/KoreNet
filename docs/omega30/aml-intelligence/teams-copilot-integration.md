# AML ↔ Teams & Copilot Integration

AML / Transaction Monitoring Intelligence surfaces aml posture, saturation warnings,
and PROPOSE-ONLY runbooks to human operators through Microsoft Teams and GitHub
Copilot / M365 Copilot. **Nothing is scaled, retuned, or resized** by these
surfaces — AML recommends; humans + the gated runbook executor act.

## Teams

AML posts operational cards to the KoreNet platform / SRE channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Node pool saturated | Adaptive Card: pool, CPU/mem saturation, recommended node count, and the `RB-AML-SCALE-NODEPOOL-UP-001` confirmation phrase. |
| Saturation forecast | Card: pool, days-to-ceiling, growth rate, and the pre-emptive `RB-AML-SCALE-NODEPOOL-UP-001` proposal. |
| Under-utilised pool | Card: pool, saturation, recommended node count, and `RB-AML-SCALE-NODEPOOL-DOWN-001`. |
| HPA mis-sized | Card: workload, current vs recommended min/max, and `RB-AML-TUNE-HPA-001`. |
| Over/under-provisioned workload | Card: workload, utilisation, state, and `RB-AML-RIGHTSIZE-REQUESTS-001`. |

Every card includes the `correlationId` and ratios as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-AML-SCALE-NODEPOOL-UP-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Scaling
that touches the production-payment path remains gated; nothing is
agent-liftable.

## Copilot / M365

The `mcp-aml-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `aml_getReport` | Live aml report from the metrics snapshot. |
| `aml_analyze` | Analyze a supplied aml snapshot. |
| `aml_headroom` | Workload headroom (over/under-provisioning). |
| `aml_hpa` | HPA min/max sizing recommendations. |
| `aml_nodepools` | Node-pool saturation status + forecast. |

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these
tools for aml SITREP and scaling decision-support. Any agent adding these
tools must declare them in its `.agent.md` in a separate PR with reviewer
sign-off.
