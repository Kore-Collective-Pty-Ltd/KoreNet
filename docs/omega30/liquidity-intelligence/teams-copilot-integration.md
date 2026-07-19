# LIQ ↔ Teams & Copilot Integration

Liquidity Risk Intelligence surfaces intraday-liquidity posture, LCR/NSFR
breaches, buffer-breach forecasts, funding-gap signals, and PROPOSE-ONLY
runbooks to human operators through Microsoft Teams and GitHub Copilot / M365
Copilot. **Nothing is funded, reserved, or transferred** by these surfaces —
LIQ recommends; humans + the gated runbook executor act.

## Teams

LIQ posts operational cards to the KoreNet treasury / liquidity channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Bucket ALERT | Adaptive Card: currency, score, matched findings (LCR/NSFR/buffer/funding-gap), and the `RB-LIQ-PREFUND-001` confirmation phrase. |
| Bucket MONITOR | Card: currency, score, LCR/NSFR ratios, and the `RB-LIQ-BUFFER-REVIEW-001` proposal. |
| Buffer-breach forecast | Card: currency, projected buffer vs min buffer, peak usage, and `RB-LIQ-INTRADAY-SMOOTHING-001`. |
| Funding-gap signal | Card: currency, known breaches, net outflow total, and `RB-LIQ-FUNDING-GAP-001`. |

Every card includes the `correlationId`, and monetary values / ratios as decimal
strings.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-LIQ-PREFUND-001
```

The card never contains an "execute" (or "fund") button — execution is out of
band via `runbooks_execute`, which additionally enforces the PNR preflight gate.
Nothing that moves funds, reserves liquidity, or executes a transfer is
agent-liftable; a human treasury/liquidity officer confirms.

## Copilot / M365

The `mcp-liquidity-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `liq_getReport` | Live liquidity report from the upstream snapshot. |
| `liq_analyze` | Analyze a supplied liquidity snapshot. |
| `liq_buckets` | Per-bucket LCR/NSFR/buffer assessment. |
| `liq_timeline` | Flattened intraday liquidity throughput timeline. |
| `liq_ratios` | LCR/NSFR proxy ratios + funding-gap report. |
| `liq_propose` | PROPOSE-ONLY runbook proposals (moves no funds). |

Authorized operational-intelligence + treasury agents (Sovereign Cloud, Copilot
Prime, Bob The Builder, The Commander, The Oracle, MASS, Inspector Gadget, The
Scribe, KoreNet Fleet Intel, Autonomous Operator, Hachiko) may consume these
tools for liquidity SITREP and funding decision-support. Any agent adding these
tools must declare them in its `.agent.md` in a separate PR with reviewer
sign-off.
