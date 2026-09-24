# NET <-> Teams & Copilot Integration

Network Path Intelligence surfaces reachability gaps, egress exposure, NSG /
route drift, and PROPOSE-ONLY runbooks to human operators through Microsoft Teams
and GitHub Copilot / M365 Copilot. **No path is opened, no egress is blocked, and
no NSG rule or route is changed** by these surfaces — NET recommends; humans + the
gated runbook executor act.

## Teams

NET posts operational cards to the KoreNet platform / SRE channel via
`msgraph_postTeamsMessage` (alerts only). Card types map to real `NetworkReport`
conditions:

| Trigger (report condition) | Card |
|---|---|
| Required path blocked (`blockedRequired`) | Adaptive Card: `source->dest:port`, rationale, and the `RB-NET-OPEN-REQUIRED-PATH-001` confirmation phrase. |
| Public egress exposed (`egressExposed`) | Card: `source->dest:port`, "allowed public egress not allowlisted", and `RB-NET-BLOCK-EGRESS-001`. |
| Over-permissive allow / NSG drift (`unexpectedAllow`, `nsgDrift`) | Card: path or NSG rule name, baseline->current access, and `RB-NET-TIGHTEN-NSG-001`. |
| Route (UDR) drift (`routeDrift`) | Card: route name, baseline->current next hop, and `RB-NET-FIX-ROUTE-001`. |
| Latency SLA breach (`latencyBreach`) | Informational card: `source->dest:port`, `latencyP95Ms` vs `latencySlaMs` (alert-only; no runbook). |

Every card includes the `correlationId`, the report roll-up (`pathCount`,
`failingCount`, `allPathsHealthy`, `proposalCount`), and per-path `status` +
`rationale` drawn directly from the `NetworkReport`.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-NET-OPEN-REQUIRED-PATH-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Nothing
that touches network reachability is agent-liftable.

## Copilot / M365

The `mcp-network-intelligence-server` exposes read-only tools to Copilot that
proxy the REST read surface:

| Tool | Backing route | Purpose |
|---|---|---|
| `net.getReport` | `GET /api/v1/network/report` | Live network report from the upstream snapshot. |
| `net.analyze` | `POST /api/v1/network/analyze` | Analyze a supplied network snapshot. |
| `net.paths` | `POST /api/v1/network/paths` | Per-path reachability / egress / latency classification. |
| `net.drift` | `POST /api/v1/network/drift` | NSG + route drift against baseline. |

### Persona & example prompts

NET presents a network-path-intelligence persona. Representative operator
prompts:

- "Which required paths are currently blocked?"
- "Show any public egress that is allowed but not allowlisted."
- "List NSG rules that have drifted from their baseline access."
- "Are any routes pointing at an unexpected next hop?"
- "Which paths breach their P95 latency SLA?"

Answers are grounded in the LICK-signed `NetworkReport`; any recommended change
is returned as a PROPOSE-ONLY runbook with its confirmation phrase.

## Authorized agents

Authorized operational-intelligence + platform agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these
tools for network SITREP and reachability / egress decision-support. Any agent
adding these tools must declare them in its `.agent.md` in a separate PR with
reviewer sign-off.