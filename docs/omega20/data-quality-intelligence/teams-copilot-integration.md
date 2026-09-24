# DQ ↔ Teams & Copilot Integration

Data Quality Intelligence (Omega 20 #14) surfaces dataset-quality posture,
failing-dataset warnings, schema-drift alerts, and PROPOSE-ONLY runbooks to
human operators through Microsoft Teams and GitHub Copilot / M365 Copilot.
**Nothing is quarantined, backfilled, reconciled, or deduped** by these surfaces
— DQ recommends; humans + the gated runbook executor act.

## Persona

DQ presents as the platform data-quality analyst: it explains *which datasets
are failing and why*, across the five deterministic dimensions (freshness,
completeness, volume, dedupe, schema), and the exact remediation runbook a human
would confirm. It answers "what is the state of my data?" — never "go fix it".

## Copilot / M365 prompts

Operators can ask, and DQ answers read-only from the live or supplied snapshot:

- "Which datasets are **failing** right now and what is each quality score?"
- "Has any dataset had **schema drift** — added, removed-required, or
  type-changed columns?"
- "Which datasets are over the **duplicate ratio** ceiling?"
- "What datasets are **stale** past their freshness SLA or volume-deficient, and
  should a **backfill** be proposed?"
- "Show the proposed remediation runbooks for the last analysis run."

## Teams

DQ posts operational cards to the KoreNet platform / data-platform channel via
`msgraph_postTeamsMessage` (alerts only). Card types map to the real report:

| Trigger | Card |
|---|---|
| Dataset failing | Adaptive Card: namespace/name, quality score, per-dimension PASS/WARN/FAIL, and the `RB-DQ-QUARANTINE-DATASET-001` confirmation phrase. |
| Schema drift detected | Card: dataset, added / removed-required / type-changed columns, and `RB-DQ-SCHEMA-RECONCILE-001`. |
| Duplicates over ceiling | Card: dataset, duplicate ratio vs ceiling, and `RB-DQ-DEDUPE-001`. |
| Stale / volume-deficient | Card: dataset, freshness age vs SLA or row-count deviation, and `RB-DQ-BACKFILL-001`. |
| Report produced | Summary card: `datasetCount`, `allDatasetsHealthy`, `failingCount`, `proposalCount`. |

Every card includes the `correlationId` and renders scores / ratios as decimal
strings (exact `Decimal`, never float).

### Confirmation gate

A runbook proposal card renders the **exact** phrase the operator must type back
to the runbook executor, e.g.:

```
CONFIRM RUNBOOK EXECUTION: RB-DQ-QUARANTINE-DATASET-001
```

The card never contains an "execute" button — execution is out of band via
`runbooks_execute`, which additionally enforces the PNR preflight gate. Nothing
is agent-liftable.

## Copilot / M365 MCP tools

The `mcp-data-quality-intelligence-server` exposes read-only / propose-only tools
to Copilot:

| Tool | Purpose |
|---|---|
| `dq_getReport` | Live data-quality report from the upstream dataset snapshot. |
| `dq_analyze` | Analyze a supplied dataset snapshot → LICK-signed report + proposals. |
| `dq_score` | Per-dataset dimension scoring (freshness/completeness/volume/dedupe/schema). |
| `dq_schema` | Schema-drift detection (added / removed-required / type-changed). |

Authorized operational-intelligence + data-platform agents (Sovereign Cloud,
KoreNet Prime, The Oracle, The Tart, LiVinci Codex, The Commander, MASS,
Inspector Gadget, The Scribe, KoreNet Fleet Intel, Autonomous Operator) may
consume these tools for data-quality SITREP and remediation decision-support.
Any agent adding these tools must declare them in its `.agent.md` in a separate
PR with reviewer sign-off.
