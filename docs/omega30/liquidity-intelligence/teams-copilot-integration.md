# LIQ ↔ Teams & Copilot Integration

Liquidity Risk Intelligence surfaces liquidity posture, ratio breaches, and
PROPOSE-ONLY runbooks to human treasury / ALM operators through Microsoft Teams
and GitHub Copilot / M365 Copilot. **No funding is raised, drawn, or moved** by
these surfaces — LIQ recommends; humans + the gated runbook executor act.

## Teams

LIQ posts operational cards to the KoreNet treasury / ALM channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| LCR below floor | Adaptive Card: entity/currency, LCR, HQLA shortfall, and the `RB-LIQ-RAISE-HQLA-001` confirmation phrase. |
| NSFR below floor | Card: entity/currency, NSFR, stable-funding gap, and `RB-LIQ-RESTRUCTURE-FUNDING-001`. |
| Intraday buffer breach | Card: entity/currency, intraday headroom, and `RB-LIQ-INTRADAY-BUFFER-001`. |
| Ratio in WATCH band | Card: entity/currency, which ratio, and the pre-emptive `RB-LIQ-FUNDING-GAP-001` proposal. |

Every card includes the `correlationId` and ratios as decimal strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-LIQ-RAISE-HQLA-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Anything
touching the production-payment path remains gated; nothing is agent-liftable.

## Copilot / M365

The `mcp-liquidity-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `liq_getReport` | Live liquidity risk report from the metrics snapshot. |
| `liq_analyze` | Analyze a supplied liquidity snapshot. |
| `liq_positions` | Per-position liquidity detail (LCR/NSFR/intraday/funding gap). |

Authorized operational-intelligence + treasury agents (Sovereign Cloud, KoreNet
Prime, Lord Vader, Admiral Togo, The Oracle, The Commander, MASS, Inspector
Gadget, The Scribe, KoreNet Fleet Intel, Autonomous Operator) may consume these
tools for liquidity SITREP and decision-support. Any agent adding these tools
declares them in its own `.agent.md` in a separate PR. Runbook execution remains
gated by the confirmation phrase + PNR preflight for every agent.
