# RES ↔ Teams & Copilot Integration

Data Residency & Sovereignty Intelligence surfaces per-asset sovereignty scores,
residency violations, and PROPOSE-ONLY runbooks to human operators through
Microsoft Teams and GitHub Copilot / M365 Copilot. **Nothing is migrated,
blocked, attached, or pinned** by these surfaces — RES recommends; humans + the
gated runbook executor act.

## Persona

RES presents as the platform's data-sovereignty analyst: it answers "is every
data asset inside its allowed residency boundary, and where is sovereignty at
risk?" with an explainable, LICK-signed verdict. It reasons over
region-of-record, out-of-boundary replication, cross-border flows, and
residency-policy coverage — and only ever proposes remediation.

## Teams

RES posts operational cards to the KoreNet compliance / platform channel via
`msgraph_postTeamsMessage` (alerts only). Card types:

| Trigger | Card |
|---|---|
| Region-of-record violation / out-of-boundary replication | Adaptive Card: asset (`namespace/name`), classification, sovereigntyScore, `regionOfRecord`, `outOfBoundaryRegions`, and the `RB-RES-MIGRATE-ASSET-001` confirmation phrase. |
| Disallowed cross-border flow | Card: asset, `crossBorderRegions`, and the `RB-RES-BLOCK-CROSSBORDER-001` proposal. |
| Residency-requiring asset with no policy | Card: asset, classification, `policyGap`, and `RB-RES-ATTACH-POLICY-001`. |
| Residency-requiring asset with no pinned region | Card: asset, classification, `regionUnpinned`, and `RB-RES-PIN-REGION-001`. |

Every card includes the `correlationId`, the asset `status` (COMPLIANT / WARN /
VIOLATION), and the `sovereigntyScore` rendered as a decimal string.

### Adaptive card fields (from the real report)

Cards are built from the `AssetResidency` records inside a signed
`ResidencyReport`: `namespace`, `name`, `classification`, `status`,
`sovereigntyScore`, `regionOfRecord`, `outOfBoundaryRegions`,
`crossBorderRegions`, `regionOfRecordViolation`, `policyGap`, `regionUnpinned`,
each dimension's PASS/WARN/FAIL (`residency`, `boundary`, `crossBorder`,
`policy`), and the per-asset `rationale`. Report-level fields shown:
`assetCount`, `violationCount`, `allAssetsCompliant`.

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-RES-MIGRATE-ASSET-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. A
residency migration, cross-border block, policy attachment, or region pin that
touches regulated data remains gated; nothing is agent-liftable.

## Copilot / M365

The `mcp-residency-intelligence-server` exposes read-only tools to Copilot:

| Tool | Purpose |
|---|---|
| `res_getReport` | Live residency report from the upstream catalog snapshot (`GET /api/v1/residency/report`). |
| `res_analyze` | Analyze a caller-supplied data-asset snapshot (`POST /api/v1/residency/analyze`). |
| `res_score` | Score a single data asset (`POST /api/v1/residency/score`). |

Typical Copilot prompts: "which assets have cross-border flows to disallowed
zones?", "show me every PII asset whose region-of-record is outside the allowed
set", "which residency-requiring assets have no policy attached?", "propose a
region pin for the unpinned SECRET assets", and "what is our overall sovereignty
posture right now?".

Authorized operational-intelligence + compliance agents (Sovereign Cloud,
KoreNet Prime, The Commander, The Oracle, MASS, Inspector Gadget, The Scribe,
The Dominatrix, The Jurist, KoreNet Fleet Intel, Autonomous Operator) may consume
these tools for residency SITREP and sovereignty decision-support. Any agent
adding these tools must declare them in its `.agent.md` in a separate PR with
reviewer sign-off.