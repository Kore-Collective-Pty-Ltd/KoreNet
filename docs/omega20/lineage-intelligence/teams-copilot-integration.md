# Teams & Copilot Integration - Data Lineage Intelligence (LIN)

> LIN surfaces lineage-graph, impact-analysis and orphan-dataset intelligence as
> Teams Adaptive Cards and Copilot answers, and offers propose-only remediation
> runbook phrases. It never executes; every remediation requires a human
> confirmation phrase through the gated runbook executor + PNR preflight.

## 1. Teams Adaptive Cards

### 1.1 Lineage SITREP card

Built from a `LineageReport`: `generatedAt`, `assetCount`, `edgeCount`,
`orphanCount`, `allAssetsReady`, `failingCount`, gap count and proposal count.
Colour reflects worst status (green = all HEALTHY, amber = DEGRADED present, red =
any FAILING).

### 1.2 Asset lineage card

Per `AssetLineage`: `assetId`, `name`, `assetType`, `owner`, `lineageScore`,
`status`, and the five dimension scores (`documentation`, `connectivity`,
`provenance`, `freshness`, `resilience`), plus `inDegree`, `outDegree`,
`downstreamImpact`, `upstreamDepth`, `isOrphan`, `isSinglePoint` and `stale`.

### 1.3 Gap + proposal card

Per `LineageGap`: `assetId`, `gapType`, `severity`, `detail`. Where a gap maps to a
runbook, the card shows a **copy phrase** (never a one-click execute):

| Gap | Phrase |
|---|---|
| `orphan_source` | `CONFIRM RUNBOOK EXECUTION: RB-LIN-ARCHIVE-ORPHAN-001` |
| `orphan_sink` | `CONFIRM RUNBOOK EXECUTION: RB-LIN-DEPRECATE-UNUSED-001` |
| `broken_lineage` | `CONFIRM RUNBOOK EXECUTION: RB-LIN-BACKFILL-UPSTREAM-001` |
| `undocumented` | `CONFIRM RUNBOOK EXECUTION: RB-LIN-DOCUMENT-LINEAGE-001` |
| `stale_propagation` / `single_point_dependency` | Advisory only - no remediation runbook |

## 2. Confirmation Gate

Cards render the phrase as copyable text only. Execution happens exclusively via the
gated runbook executor, which requires the exact `CONFIRM RUNBOOK EXECUTION: <id>`
phrase plus PNR preflight. No Teams action button bypasses this gate.

## 3. Copilot Prompts

- "Which datasets are orphan sources right now?"
- "What breaks downstream if the customers table changes?"
- "What's our overall data-lineage health posture today?"
- "Which assets have broken (dangling) lineage edges?"
- "Where do we have a single point of dependency with high blast radius?"
- "Which high-impact assets are still undocumented?"
- "What lineage remediation should we do next?"

Copilot answers from the signed `LineageReport` (via the MCP tools) and, for
remediation, returns the propose-only runbook phrase for a human to confirm.

## 4. MCP Tools

| Tool | Purpose | Access |
|---|---|---|
| `lin.getReport` | Latest LICK-signed lineage report | READ |
| `lin.analyze` | Analyze a supplied inventory | READ |
| `lin.graph` | Scored lineage graph (no signature) | READ |
| `lin.impact` | Impact analysis (downstream blast radius + upstream depth) | READ |

Every tool call is correlationId-tagged; failures route to
`korenet-infrastructure-errors`. None can archive an asset, backfill an upstream,
deprecate a dataset, edit a lineage edge or execute any runbook.

## 5. Authorized Agents

Read-only LIN intelligence is available to operational-intelligence and
data-governance agents (e.g. Sovereign Cloud, Copilot Prime, The Commander,
KoreNet Fleet Intel, Inspector Gadget, The Scribe, The Oracle, LiVinci Codex).
Any agent needing these tools declares them in its own `.agent.md` in a separate
PR. Runbook execution remains gated by the confirmation phrase + PNR preflight for
every agent.
