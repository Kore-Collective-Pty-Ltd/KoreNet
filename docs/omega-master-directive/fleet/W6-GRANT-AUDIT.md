# W6-GRANT-AUDIT — Agent Tool-Grant Remediation (Wave 6)

Branch: `fix/omega-portal-img`. Scope: `.github/agents/*.agent.md` tool grants vs the
AGENTS.md "Tool Access Summary" + authorized-agent lists, plus stale MCP grants.
Source inventory: `docs/omega-master-directive/fleet/MCP-GATE-AUDIT.md`
(288 manifest-level violations) and `CONSOLIDATED-GAPS.md` line 77.
AGENTS.md itself was NOT modified (agent governance amendments are forbidden).
No code touched. No commits made. All edits are single-line `tools:` frontmatter
changes — fully reversible via `git checkout`.

Tool inventories were verified against server source before narrowing:
`Tools/mcp-eventbus-server` (6 tools), `mcp-graph-server` (7), `mcp-devin-server`
(3), `mcp-github-server` (5), `mcp-korenet-server` (7), `mcp-koreoracle-server` (12).
The `server/tool` narrow-grant syntax used matches the existing precedent already
present in the bank/edge/rail manifests (`eventbus-mcp/eventbus_peek`, etc.).

## Violation counts by category

| Category | Count | Disposition |
|---|---|---|
| Total wave-2 violations | 288 manifest-level (7 surfaces) | see below |
| — eventbus lifecycle wildcard over-grant | 45 | REMEDIATED (narrowed) |
| — graph subscription-write wildcard over-grant | 48 | REMEDIATED (narrowed) |
| — devin gated-write wildcard over-grant | 36 | REMEDIATED (narrowed) |
| — koreoracle consumer wildcard over-grant | 38 | NEEDS-OWNER |
| — github commentOnIssue wildcard over-grant | 42 | REMEDIATED (narrowed) |
| — fleet-topology/heartbeat wildcard over-grant | 35 | REMEDIATED (narrowed) |
| — kubernetes/* universal prohibition | 44 | NEEDS-OWNER |
| Stale `postgres-mcp/*` grants | 59 manifests | REMEDIATED (removed) |
| Undocumented `servicebus-mcp/*` grants | 41 manifests | NEEDS-OWNER |
| SAFE-ADD (authorized grant missing from manifest) | 0 | none needed — verified all authorized agents already hold their grants |

## Edits applied (62 files under `.github/agents/`)

All changes preserve every capability AGENTS.md documents for the agent and remove
only capabilities AGENTS.md gates to lists the agent is not on.

1. **`postgres-mcp/*` removed from 59 manifests.** PostgreSQL is retired by owner
   directive (epic #7978); AGENTS.md "Azure SQL / Fabric Data MCP Tools" states the
   `postgres-mcp` server "has been replaced by" `mcp-sql-server` + `fabric-proxy-mcp`.
   Agents retain DB read access via `fabric-proxy-mcp/*` (already on 64 manifests)
   and mesh-visible Azure SQL reads.

2. **Wildcard narrowed to documented tool subsets for non-authorized agents**
   (206 manifest-surface corrections; an agent can appear under several surfaces):

   | Surface | Agents narrowed | Replacement grant |
   |---|---|---|
   | `eventbus-mcp/*` | 45 | `eventbus-mcp/eventbus_peek` + `eventbus-mcp/eventbus_publish` (peek = documented READ; publish = WRITE "audit/alert events only", no per-agent list in AGENTS.md; matches existing bank-agent precedent) |
   | `graph-mcp/*` | 48 | `graph-mcp/msgraph_listSubscriptions` + `graph-mcp/msgraph_postTeamsMessage` (subscription inspection fleet-wide per topology meshVisibility; postTeamsMessage allowed for all agents; subscribe/renew/delete removed — manager-gated) |
   | `devin-mcp/*` | 36 | `devin-mcp/devin_getSession` (READ mesh-visible to all; createSession/postMessage removed — gated to 7 engineering-authority agents) |
   | `github-mcp/*` | 42 | `github-mcp/github_getRepo` + `github_listPullRequests` + `github_listIssues` + `github_listWorkflowRuns` (reads mesh-visible to all; commentOnIssue removed — gated to benjii-prime, the-scribe, inspector-gadget) |
   | `korenet-mcp/*` | 35 | `korenet-mcp/korenet_getSettlementTotals` + `getPendingSettlements` + `getReconciliationSummary` + `getExceptionSummary` + `getSlaStatus` (the 5 ungated reads; getFleetTopology/getAgentHeartbeats removed — restricted to 11 agents) |

   Authorized agents kept their wildcards untouched (verified: all 14 eventbus
   consumers, 9 graph managers, 7 devin agents, 3 github-write agents, 11
   fleet-topology agents, 6 golive agents already hold correct grants — 0 missing).

3. **Verification:** post-edit scan shows 0 remaining wildcard/gated-tool violations
   on the 5 remediated surfaces; all 70 manifests still parse as valid YAML
   frontmatter with well-formed `tools:` lists.

## NEEDS-OWNER items (not changed — reason each)

1. **`koreoracle-mcp/*` on 38 unauthorized manifests** (53 hold the wildcard; 15 are
   authorized consumers). All 12 koreoracle tools are READs, but AGENTS.md states
   non-listed agents "must add them … in a separate PR". Unlike the other surfaces
   there is no documented partial subset to narrow to — remediation means total
   revocation of a live LICK-signed/PNR-gated market-data surface. Several holders
   (livinci, mass, morrison, korehq, the-oracle-adjacent analytics agents) plausibly
   consume it. Owner should either approve revocation or extend the authorized list.

2. **`kubernetes/*` on 44 manifests.** No `mcp-kubernetes` server exists in
   `Tools/`, `deploy/k8s/`, or `config/fleet/mcp-hub.json` — the grant binds to an
   unresolved runtime tool namespace (alongside `docker/*`, `playwright/*`).
   AGENTS.md prohibits direct workload *actions* for every agent, but whether the
   wildcard includes permitted read ops cannot be determined. Removing could break
   legitimate kubectl-style reads; keeping it may permit prohibited actions.

3. **`servicebus-mcp/*` on 41 manifests.** The server exists (`Tools/mcp-servicebus-server`)
   and AGENTS.md's mission includes "Error routing: publishing events to Azure
   Service Bus", but the surface is absent from `mcp-hub.json` and the AGENTS.md
   Tool Access Summary — an undocumented direct-Service-Bus grant that may bypass
   the gated `eventbus_*` tool surface and peek-lock discipline. Recommend owner
   either register it in the hub with an appropriate tier or approve removal.

4. **`github/*` (43 manifests) and `io.github.github/github-mcp-server/*` (42
   manifests)** — namespaces that could not be resolved to a documented server.
   If either fronts `commentOnIssue`-equivalent writes, the same 42-agent over-grant
   applies underneath the narrowed `github-mcp` grants. Needs owner confirmation of
   which server these bind.

5. **`msgraph_sendMail`** — served by `mcp-graph-server` (requires Mail.Send),
   referenced as an ops surface in `config/fleet/communication-fabric.v777.yaml:121`,
   but absent from the AGENTS.md tool list. It remains reachable via `graph-mcp/*`
   wildcards held by the 9 authorized subscription managers (and was removed from
   non-manager manifests by the narrowing). Recommend documenting it in AGENTS.md
   or gating it explicitly.

6. **Residual stale `postgres-mcp` references in runtime config** (not manifests):
   - `config/fleet/mcp-hub.json` — `postgres` server entry still `"tier": "Read",
     "deployed": true`.
   - `config/fleet/quantum-sovereign-mesh-topology.option3.yaml` — meshVisibility
     line 590, liveIntegrations lines 823, 870.
   - `config/fleet/service-inventory.option3.yaml:588`,
     `config/fleet/benjii-prime-control-plane-integration.option3.yaml` (lines 6, 182,
     187, 391 — describes read/write data paths via postgres-mcp),
     `config/fleet/apim-api-catalog.v1.json` (lines 572, 1292).
   These are runtime mesh/config surfaces; changing them alters service discovery
   and integration posture — owner decision required.

7. **AGENTS.md internal inconsistency (cannot fix — governance file):** the Tool
   Access Summary (lines 348–353) still documents `postgres.query/listSchemas/
   listTables/describeTable` READs while the Azure SQL section (line 611) declares
   PostgreSQL retired. Owner should strike the stale block.

8. **Prose drift in 5 manifests** referencing `postgres-mcp` reads in body text
   (benjii-prime, emperor-satoshi, eternal-dragon-kingdom, morrison, tokoloshe).
   Left unchanged — descriptive text, not grants; recommend owner-approved prose
   update to point at `fabric-proxy-mcp` / `sql-mcp`.

9. **Policy discrepancy to reconcile:** `quantum-sovereign-mesh-topology.option3.yaml:634`
   comments `eventbus-mcp` as "eventbus_peek/receive read; publish/… stay gated",
   while AGENTS.md gates receive/complete/abandon/deadletter to the 14 consumer
   agents and places no agent list on publish. This audit followed AGENTS.md
   (kept `eventbus_peek` + `eventbus_publish`, dropped the 4 lifecycle ops for
   non-consumers). Owner should confirm publish's intended posture.

10. **Watch items carried forward (unchanged):** `runbook-mcp/*` (53 manifests —
    universally gated by confirmation phrase + PNR), `fabric-proxy-mcp/*` (64),
    brain-layer servers incl. `sovereign-signing-mcp` breadth (~43), hub Read-tier
    verification items (atomic-settlement, escrow-smart-contracts, benjii-controlplane,
    apex-elite, korenet-platform). Hub tier misclassifications `economic-brain` and
    `simulation` were verified ALREADY `WriteGated` in `mcp-hub.json` (wave-3 fix) — skipped.

## Method note

Violation lists were recomputed live against all 70 manifests rather than trusted
stale: counts matched the wave-2 audit exactly (45/48/36/38/42/35/44 = 288).
Corrections were applied only where the resulting grant equals the AGENTS.md
posture for that agent; anything requiring a judgment call on live, undocumented,
or ambiguously-bound surfaces was deferred as NEEDS-OWNER.
