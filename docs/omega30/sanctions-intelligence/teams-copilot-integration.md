# SANC ↔ Teams & Copilot Integration

Sanctions & Watchlist Screening Intelligence surfaces screening posture, true-match
alerts, review-band candidates, false positives, and PROPOSE-ONLY runbooks to
human compliance officers through Microsoft Teams and GitHub Copilot / M365
Copilot. **Nothing is blocked, cleared, or escalated** by these surfaces — SANC
recommends; humans + the gated runbook executor act.

## Teams

SANC posts operational cards to the KoreNet compliance channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| True match on active list | Adaptive Card: subject, list source, matched name, match tier, score, and the `RB-SANC-ESCALATE-TRUE-MATCH-001` confirmation phrase. |
| Review-band candidate | Card: subject, list source, score, review band, and the `RB-SANC-TUNE-FUZZY-THRESHOLD-001` proposal. |
| Disambiguated false positive | Card: subject, entry, disambiguation reason, and `RB-SANC-CLEAR-FALSE-POSITIVE-001`. |
| Stale watchlist | Card: list source, hours since refresh, SLA, and `RB-SANC-REFRESH-WATCHLIST-001`. |

Every card includes the `correlationId` and scores as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the officer must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-SANC-ESCALATE-TRUE-MATCH-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Any
sanctions decision touching the production-payment path remains gated; nothing
is agent-liftable.

## Copilot / M365

The `mcp-sanctions-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `sanctionsScreening_report` | Live screening report from the upstream watchlist batch. |
| `sanctionsScreening_screen` | Screen a supplied batch of subjects + entries. |
| `sanctionsScreening_listFreshness` | Per-list watchlist freshness / staleness. |
| `sanctionsScreening_falsePositives` | Disambiguated (false-positive) hits. |

Authorized operational-intelligence + compliance agents (Sovereign Cloud, Copilot
Prime, The Commander, The Oracle, MASS, Inspector Gadget, The Scribe, KoreNet
Fleet Intel, Autonomous Operator, Hachiko) may consume these tools for sanctions
SITREP and screening decision-support. Any agent adding these tools must declare
them in its `.agent.md` in a separate PR with reviewer sign-off.
