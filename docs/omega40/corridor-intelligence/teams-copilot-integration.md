# CORRIDOR ↔ Teams & Copilot Integration

Corridor Performance Intelligence surfaces corridor health, SLA breaches, cost /
spread warnings and PROPOSE-ONLY runbooks to human operators through Microsoft
Teams and GitHub Copilot / M365 Copilot. **Nothing is rerouted, throttled,
alerted, or repriced** by these surfaces — CORRIDOR recommends; humans + the
gated runbook executor act.

## Teams

CORRIDOR posts operational cards to the KoreNet platform / payment-ops channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Corridor FAILING (success rate below floor) | Adaptive Card: corridor, route key, success rate, and the `RB-COR-REROUTE-CORRIDOR-001` confirmation phrase. |
| Latency SLA breach (p95 over target) | Card: corridor, route key, p95 vs target, and the `RB-COR-RAISE-SLA-ALERT-001` proposal. |
| Cost / spread elevated | Card: corridor, route key, cost ratio, FX spread bps, and `RB-COR-RENEGOTIATE-FEE-001`. |
| Reliability degraded (tail ratio over ceiling) | Card: corridor, route key, tail ratio (p99/p50), and `RB-COR-THROTTLE-CORRIDOR-001`. |

Every card includes the `correlationId` and ratios/scores/bps as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-COR-REROUTE-CORRIDOR-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Any
action that touches the production-payment routing path remains gated; nothing is
agent-liftable.

## Copilot / M365

The `mcp-corridor-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `corridorIntel_getReport` | Live corridor report from the metrics snapshot. |
| `corridorIntel_analyze` | Analyze a supplied corridor snapshot (propose-only). |
| `corridorIntel_latency` | Per-corridor latency view (p50/p95/p99, breach, headroom, tail ratio). |
| `corridorIntel_routing` | Route recommendations (preferred corridor per route; reroute advised). |

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Admiral Togo, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these
tools for corridor SITREP and routing decision-support. Any agent adding these
tools must declare them in its `.agent.md` in a separate PR with reviewer
sign-off.
