# VEN ↔ Teams & Copilot Integration

Licensing & Vendor Spend Intelligence (Omega 20 #26) surfaces vendor-spend
posture, failing-license warnings, contract-risk alerts, and PROPOSE-ONLY
runbooks to human operators through Microsoft Teams and GitHub Copilot / M365
Copilot. **Nothing is rightsized, reconciled, consolidated, or renewed** by
these surfaces — VEN recommends; humans + the gated runbook executor act.

## Persona

VEN presents as the platform licensing & vendor-spend analyst: it explains
*which licenses are failing and why*, across the five deterministic dimensions
(renewal, utilisation, rightsizing, spend, contract), and the exact remediation
runbook a human would confirm. It answers "what is the state of my vendor
spend?" — never "go cancel it".

## Copilot / M365 prompts

Operators can ask, and VEN answers read-only from the live or supplied snapshot:

- "Which licenses are **failing** right now and what is each license score?"
- "Which licenses have **contract risk** — missing-required, tier-changed,
  locked-waste, or unexpected added entitlements?"
- "Which licenses are over the **wasted-spend** ceiling, and how much per month?"
- "Which licenses are **badly rightsized** (seat count vs need) and should a
  **consolidation** be proposed?"
- "Which licenses have a **renewal** inside the review window, and show the
  proposed review runbooks for the last analysis run."

## Teams

VEN posts operational cards to the KoreNet platform / finance-ops channel via
`msgraph_postTeamsMessage` (alerts only). Card types map to the real report:

| Trigger | Card |
|---|---|
| License failing | Adaptive Card: vendor/name, license score, per-dimension PASS/WARN/FAIL, and the `RB-VEN-RIGHTSIZE-LICENSE-001` confirmation phrase. |
| Contract risk detected | Card: license, missing-required / tier-changed / locked-waste / added entitlements, and `RB-VEN-CONTRACT-RECONCILE-001`. |
| Rightsizing failure | Card: license, seats purchased vs needed deviation, and `RB-VEN-CONSOLIDATE-001`. |
| Renewal / wasted spend | Card: license, renewal window or wasted monthly spend (currency-aware), and `RB-VEN-RENEWAL-REVIEW-001`. |
| Report produced | Summary card: `licenseCount`, `allLicensesHealthy`, `failingCount`, `proposalCount`. |

Every card includes the `correlationId` and renders scores / ratios / money as
decimal strings (exact `Decimal`, never float).

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-VEN-RIGHTSIZE-LICENSE-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Nothing
is agent-liftable.

## Copilot / M365 MCP tools

The `mcp-vendor-intelligence-server` exposes read-only / propose-only tools to
Copilot:

| Tool | Purpose |
|---|---|
| `ven_getReport` | Live vendor-spend report from the upstream spend snapshot. |
| `ven_analyze` | Analyze a supplied spend snapshot → LICK-signed report + proposals. |
| `ven_score` | Per-license dimension scoring (renewal/utilisation/rightsizing/spend/contract). |
| `ven_contract` | Entitlement contract-risk detection (missing-required / tier-change / locked-waste / added). |

Authorized operational-intelligence + finance-ops agents (Sovereign Cloud,
KoreNet Prime, The Oracle, The Tart, LiVinci Codex, The Commander, MASS,
Inspector Gadget, The Scribe, KoreNet Fleet Intel, Autonomous Operator) may
consume these tools for vendor-spend SITREP and remediation decision-support.
Any agent adding these tools must declare them in its `.agent.md` in a separate
PR with reviewer sign-off.
