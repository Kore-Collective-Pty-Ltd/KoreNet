# SANC ↔ Teams & Copilot Integration

Sanctions & Watchlist Screening Intelligence surfaces screening posture, watchlist
matches, and PROPOSE-ONLY runbooks to human operators through Microsoft Teams and
GitHub Copilot / M365 Copilot. **Nothing is blocked, held, frozen, rejected, or
filed** by these surfaces — SANC recommends; humans + the gated runbook executor
act.

## Teams

SANC posts operational cards to the KoreNet compliance / SRE channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Party HIT | Adaptive Card: party identifier, best score, matched watchlist source(s), and the `RB-SANC-PROPOSE-ESCALATE-HIT-001` confirmation phrase. |
| High-severity HIT (OFAC/UN) | Card: party identifier, sources, and the `RB-SANC-FILE-SAR-REVIEW-001` regulatory-filing-review proposal. |
| Party REVIEW | Card: party identifier, best score, and `RB-SANC-REVIEW-POTENTIAL-001`. |
| Potential false positive | Card: party identifier, potential-match detail, and `RB-SANC-CLEAR-FALSE-POSITIVE-001`. |

Every card includes the `correlationId` and scores as decimal strings. Party
names (PII) are never rendered — only party identifiers and public watchlist
labels.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-SANC-PROPOSE-ESCALATE-HIT-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Anything
that touches the production-payment path remains gated; nothing is
agent-liftable. SANC blocks, holds, freezes, and files nothing.

## Copilot / M365

The `mcp-sanctions-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `sanc_getReport` | Live sanctions-screening report from the upstream snapshot. |
| `sanc_analyze` | Analyze a supplied screening snapshot (parties + watchlist). |
| `sanc_parties` | Per-party screening assessment. |

Authorized compliance + operational-intelligence agents (Sovereign Cloud, Copilot
Prime, The Commander, The Oracle, MASS, Inspector Gadget, The Scribe, KoreNet
Fleet Intel, The Dominatrix, The Jurist, Sentinel, Autonomous Operator) may
consume these tools for sanctions SITREP and screening decision-support. Any agent
adding these tools must declare them in its `.agent.md` in a separate PR with
reviewer sign-off.
