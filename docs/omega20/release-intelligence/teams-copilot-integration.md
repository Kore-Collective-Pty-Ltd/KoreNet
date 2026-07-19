# REL ↔ Teams & Copilot Integration

Release Train Intelligence (Omega 20 #20) surfaces release-readiness posture,
blocked-service warnings, change-collision alerts, and PROPOSE-ONLY runbooks to
human operators through Microsoft Teams and GitHub Copilot / M365 Copilot.
**Nothing is scheduled, held, resolved, or frozen** by these surfaces — REL
recommends; humans + the gated runbook executor act.

## Persona

REL presents as the platform release manager: it explains *which services are
ready or blocked and why*, across the five deterministic dimensions (tests,
dependencies, freeze, blockers, approvals), which services collide on a shared
interface, and the exact release runbook a human would confirm. It answers "is
this train ready to ship?" — never "go ship it".

## Copilot / M365 prompts

Operators can ask, and REL answers read-only from the live or supplied snapshot:

- "Which services are **blocked** right now and what is each readiness score?"
- "Are any services **colliding** on a shared interface in this train, and how
  severe?"
- "Which services are inside a **freeze window** or below the approval
  threshold?"
- "Which services have **failing tests** or unsatisfied dependencies, and should
  a **hold** be proposed?"
- "Show the proposed release runbooks for the last analysis run."

## Teams

REL posts operational cards to the KoreNet platform / release-management channel
via `msgraph_postTeamsMessage` (alerts only). Card types map to the real report:

| Trigger | Card |
|---|---|
| Service blocked | Adaptive Card: service/team, readiness score, per-dimension PASS/WARN/FAIL, and the `RB-REL-HOLD-SERVICE-001` confirmation phrase. |
| Change collision detected | Card: shared interface, colliding services, severity, and `RB-REL-RESOLVE-COLLISION-001`. |
| AT_RISK near freeze | Card: service, freeze window, readiness score, and `RB-REL-EXTEND-FREEZE-001`. |
| Train ready | Card: READY services, absence of HIGH collision, and `RB-REL-SCHEDULE-TRAIN-001`. |
| Report produced | Summary card: `serviceCount`, `allServicesReady`, `blockedCount`, `collisionCount`, `proposalCount`. |

Every card includes the `correlationId` and renders scores / ratios as decimal
strings (exact `Decimal`, never float).

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-REL-SCHEDULE-TRAIN-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Nothing
is agent-liftable.

## Copilot / M365 MCP tools

The `mcp-release-intelligence-server` exposes read-only / propose-only tools to
Copilot:

| Tool | Purpose |
|---|---|
| `rel_getReport` | Live release-readiness report from the upstream train snapshot. |
| `rel_analyze` | Analyze a supplied train snapshot → LICK-signed report + proposals. |
| `rel_score` | Per-service dimension scoring (tests/dependencies/freeze/blockers/approvals). |
| `rel_collisions` | Change-collision detection across shared interfaces. |

Authorized operational-intelligence + release-management agents (Sovereign Cloud,
Copilot Prime, The Oracle, The Tart, LiVinci Codex, The Commander, MASS,
Inspector Gadget, The Scribe, KoreNet Fleet Intel, Autonomous Operator) may
consume these tools for release-readiness SITREP and go/no-go decision-support.
Any agent adding these tools must declare them in its `.agent.md` in a separate
PR with reviewer sign-off.
