# Teams & Copilot Integration — Backup & DR Readiness Intelligence (DR)

> DR surfaces backup-freshness, RPO/RTO-gap and restore-drill intelligence as Teams
> Adaptive Cards and Copilot answers, and offers propose-only remediation runbook
> phrases. It never executes; every remediation requires a human confirmation phrase
> through the gated runbook executor + PNR preflight.

## 1. Teams Adaptive Cards

### 1.1 DR Readiness SITREP card

Built from a `ReadinessReport`: `generatedAt`, `resourceCount`,
`allResourcesReady`, `failingCount`, gap count and proposal count. Colour reflects
worst status (green = all HEALTHY, amber = DEGRADED present, red = any FAILING).

### 1.2 Resource readiness card

Per `ResourceReadiness`: `resourceName`, `tier`, `readinessScore`, `status`, and
the five dimension scores (`backupFreshness`, `rpoCompliance`, `rtoReadiness`,
`drillRecency`, `retentionCompliance`), plus `backupAgeHours`,
`impliedRpoMinutes`, `drillAgeDays`, `hasReplica`, `replicaRegion`.

### 1.3 Gap + proposal card

Per `ReadinessGap`: `resourceName`, `gapType`, `severity`, `detail`. Where a gap
maps to a runbook, the card shows a **copy phrase** (never a one-click execute):

| Gap | Phrase |
|---|---|
| `stale_backup` | `CONFIRM RUNBOOK EXECUTION: RB-DR-TRIGGER-BACKUP-001` |
| `rpo_breach` | `CONFIRM RUNBOOK EXECUTION: RB-DR-TIGHTEN-SCHEDULE-001` |
| `no_drill` / `stale_drill` | `CONFIRM RUNBOOK EXECUTION: RB-DR-SCHEDULE-DRILL-001` |
| `no_replica` / `rto_gap` | `CONFIRM RUNBOOK EXECUTION: RB-DR-ADD-REPLICA-001` |
| `retention_short` | `CONFIRM RUNBOOK EXECUTION: RB-DR-EXTEND-RETENTION-001` |

## 2. Confirmation Gate

Cards render the phrase as copyable text only. Execution happens exclusively via the
gated runbook executor, which requires the exact `CONFIRM RUNBOOK EXECUTION: <id>`
phrase plus PNR preflight. No Teams action button bypasses this gate.

## 3. Copilot Prompts

- "Which resources have stale backups right now?"
- "Show me the RPO breaches for tier-1 resources."
- "What's our overall DR readiness posture today?"
- "Which resources have no restore drill or an overdue drill?"
- "Where do we have an RTO gap with no replica?"
- "What DR remediation should we do next?"

Copilot answers from the signed `ReadinessReport` (via the MCP tools) and, for
remediation, returns the propose-only runbook phrase for a human to confirm.

## 4. MCP Tools

| Tool | Purpose | Access |
|---|---|---|
| `dr.getReport` | Latest LICK-signed readiness report | READ |
| `dr.analyze` | Analyze a supplied inventory | READ |
| `dr.resources` | Per-resource readiness (no signature) | READ |
| `dr.gaps` | Readiness gaps + propose-only runbooks | READ |

Every tool call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`. None can trigger a backup, schedule a drill,
provision a replica or execute any runbook.

## 5. Authorized Agents

Read-only DR intelligence is available to operational-intelligence and continuity
agents (e.g. Sovereign Cloud, KoreNet Prime, The Commander, KoreNet Fleet Intel,
Inspector Gadget, The Scribe, Hachiko, Sentinel). Any agent needing these tools
declares them in its own `.agent.md` in a separate PR. Runbook execution remains
gated by the confirmation phrase + PNR preflight for every agent.
