# API ↔ Teams & Copilot Integration

API Contract Intelligence surfaces apicontract posture, saturation warnings,
and PROPOSE-ONLY runbooks to human operators through Microsoft Teams and GitHub
Copilot / M365 Copilot. **Nothing is scaled, retuned, or resized** by these
surfaces — API recommends; humans + the gated runbook executor act.

## Teams

API posts operational cards to the KoreNet platform / SRE channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Node pool saturated | Adaptive Card: pool, CPU/mem saturation, recommended node count, and the `RB-API-SCALE-NODEPOOL-UP-001` confirmation phrase. |
| Saturation forecast | Card: pool, days-to-ceiling, growth rate, and the pre-emptive `RB-API-SCALE-NODEPOOL-UP-001` proposal. |
| Under-utilised pool | Card: pool, saturation, recommended node count, and `RB-API-SCALE-NODEPOOL-DOWN-001`. |
| HPA mis-sized | Card: workload, current vs recommended min/max, and `RB-API-TUNE-HPA-001`. |
| Over/under-provisioned workload | Card: workload, utilisation, state, and `RB-API-RIGHTSIZE-REQUESTS-001`. |

Every card includes the `correlationId` and ratios as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-API-SCALE-NODEPOOL-UP-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Scaling
that touches the production-payment path remains gated; nothing is
agent-liftable.

## Copilot / M365

The `mcp-api-contract-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `api_getReport` | Live apicontract report from the metrics snapshot. |
| `api_analyze` | Analyze a supplied apicontract snapshot. |
| `api_headroom` | Workload headroom (over/under-provisioning). |
| `api_hpa` | HPA min/max sizing recommendations. |
| `api_nodepools` | Node-pool saturation status + forecast. |

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these
tools for apicontract SITREP and scaling decision-support. Any agent adding these
tools must declare them in its `.agent.md` in a separate PR with reviewer
sign-off.
