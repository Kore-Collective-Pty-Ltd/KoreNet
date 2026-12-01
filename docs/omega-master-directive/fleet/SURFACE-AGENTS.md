# SURFACE-AGENTS — Agent/MCP payment & scale authority surface map
**Agent:** SURFACE-AGENTS (explore) — report adopted by orchestrator
**Date:** 2026-11-22

## Executive summary

- **44 "maximal grant" (v777) agents** — each manifest carries the same ~90-server
  wildcard catalogue incl. `eventbus-mcp/*`, `kubernetes/*`, `runbook-mcp/*`,
  `payments-mcp/*`, `settlement-mcp/*`, `korenet-treasury-ops-mcp/*`, `devin-mcp/*`
  + built-ins `vscode, execute, read, agent, edit, search, web, browser, todo`.
  Documented at `.github/agents/benjii-prime.agent.md:13-16`: identity/tool grant
  only — never lifts the state-change gate.
- **26 least-privilege/scoped agents** — bank/edge/rail trios (read-only),
  OMEGAFINAL trio, workers, candidates, orchestrator, sniff-sniff, etc.
- **Runtime layer** — `infra/mcp-watchdog/agent-mcp-integration.json` (42 agents),
  `config/fleet/mcp-hub.json` (authoritative hub: `tier=Read` vs `tier=WriteGated`).

## Governance divergences (flagged, not silently fixed)

1. **Wildcard vs AGENTS.md authorized lists** — AGENTS.md limits
   `eventbus_receive/complete/abandon/deadletter` to ~13 named agents
   (`AGENTS.md:417-436`); **59 manifests declare `eventbus-mcp/*`** (44 mega +
   15 least-privilege). `kubernetes/*` in 44 manifests, `runbook-mcp/*` in 53.
   `golive-mcp/*` matches AGENTS.md exactly (6 agents). Enforcement is server-side
   (WriteGated tier + confirmation phrase + PNR preflight + LICK HMAC) — the
   divergence is declared-vs-enforced authority. **Agent manifests are gated
   governance artifacts — reported to owner, not edited.**
2. **`execute` terminal** — 69/70 manifests; implicit kubectl/script path — the
   widest practical scale/initiate surface; runtime credential posture is what
   bounds it.
3. **`mcp-sovereign-gateway-server`** — registers `nodedesk.usettl_admit` and
   `nodedesk.crossing_create` marked STATE-CHANGING yet `config/fleet/mcp-hub.json:56`
   lists the server `tier: "Read"` — mislabel corrected by orchestrator to WriteGated.
   `korenet.mcp_call` universal proxy can reach any fleet MCP tool (downstream
   gates still apply).
4. **No direct payment-initiate MCP tool exists anywhere.** Money movement lives
   solely inside `Tools/runbook-executor/src/index.ts` gated by
   `CONFIRM RUNBOOK EXECUTION: <runbookId>` + PNR preflight + LICK. All payment /
   settlement / korepay / bank MCP servers are read-only observability;
   `*_proposeRunbook` tools only emit proposals.
5. `services/benjii-prime/app.py:1240-1269,2247-2350` — commit-word detector +
   payment validator ("PAYMENTS ZERO TRUST — explicit approval required for every
   payment") — gate layer, not executor.
6. `.devin/agents/*.md` are generated mirrors of `.github/agents` — no
   independent grants.

## Key tool/surface table

| Tool/server | File | Surface |
|---|---|---|
| `payments_*` (9 read tools + proposeRunbook) | `Tools/mcp-payments-server/src/index.ts:174-419` | observes/reports/routes(proposal) — never executes |
| `settlement_*` (9 read + proposeRunbook) | `Tools/mcp-settlement-server/src/index.ts:198-308` | observes/reports/routes(proposal) |
| `atomicSettlement_*` | `Tools/mcp-atomic-settlement-server/src/index.ts:95-181` | observes/reports/routes(proposal) |
| `korepay_*` | `Tools/mcp-korepay-server/src/index.ts:128-215` | observes/reports |
| `eventbus_peek/receive/complete/abandon/deadletter/publish` | `Tools/mcp-eventbus-server/src/index.ts:340-698` | observes + peek-lock lifecycle writes + publish |
| `korenet-treasury-ops-mcp` (~25 tools) | `Tools/mcp-treasury-ops-server/src/index.ts:457-1030` | routes/observes/records; `fabricWrite` sole durable write |
| `runbooks_execute` + payment/k8s schemas | `Tools/runbook-executor/src/index.ts` (kubectl ~1769-2098; payment ~2625+) | **initiates/scales/records — sole execution path; phrase+PNR+LICK gated** |
| `nodedesk.usettl_admit`, `nodedesk.crossing_create` | `Tools/mcp-sovereign-gateway-server/src/index.ts:1662-1669` | initiates (desk admission/crossing) — confirm-phrase gated; no manifest grant |
| `korenet.mcp_call` proxy | same file :1613-1644 | routes to any fleet tool |
| `golive_*` | `Tools/mcp-golive-server` | observes/reports/propose-only |
| `bank_*`, `korevaults_*`, `corebanking_*`, `ledger_*`, `ull_*`, `escrow_*`, `reconciliation_*`, `railsync_*`, `gbcc_*`, `forex_*`, `stablecoin_*`, `blockchainmonitor_*`, `koreoracle_*`, `fundstracker_*` | respective `Tools/mcp-*-server` | observes/reports |
| `devin_getSession/createSession/postMessage` | mcp-devin (hub WriteGated) | routes/initiates autonomous sessions (gated) |
| Watchdog Docker restarts | `infra/mcp-watchdog/mcp-servers.json:32+` | infra recovery scaling |
| `logicapps` triggerRun | hub `mcp-hub.json:30` | PNR-gated write |

## Scale surfaces

- `kubernetes/*` — 44 manifests (declared Copilot k8s toolset; runtime surfacing
  unverifiable from repo — treated as declared).
- `execute` terminal — 69 manifests; can run `kubectl scale` + operator scripts
  (`Tools/transfer_execute.py`, `Tools/seed_nostro_and_payments.py`,
  `Tools/broadcast_and_finalize_1b_dixon.py`) where credentials exist.
- `Tools/runbook-executor` — deployment/statefulset/replica schemas + kubectl
  (~lines 1769-2098); gated.
- Autoheal `stateChangingRemediationGated: true` —
  `config/fleet/quantum-sovereign-mesh-topology.option3.yaml:416`.
- `meshVisibility.readToolsFleetWide` (`:645-666`) — runtime justification for
  the mega-grants: every read tool is loadable by any agent.

## Agent tier inventory

- Mega-grant (44): admiral-togo, ananzi, anna, autonomous-operator, benjii-prime,
  bob-the-builder, bryan-fury, bunny, captain-balto, captain-benton, copilot-prime,
  emperor-satoshi, eternal-dragon-kingdom, frontliners, graph-agent, hachiko,
  hardkore-team, hummingbird, inspector-gadget, invisible-force, invisible-hand,
  king-kong, kore-ops-01, koredoctor, korehq, koremesh, korenet-fleet, krypto,
  lex, livinci, livinci-codex, lord-vader, mass, morrison, quantum-satellite-mesh,
  sentinel, sovereign-cloud, the-commander, the-dominatrix, the-jurist,
  the-oracle, the-scribe, the-tart, tokoloshe.
- `eventbus-mcp/*` non-mega (15): builder-agent, deployer-agent, worker-swarm,
  chain-index-agent, corridor-agent, settlement-reconciliation-agent,
  liquidity-agent, liquidity-oracle-agent, sniff-sniff, orchestrator,
  hydration-agent, topology-agent, omegafinal-certification-authority,
  omegafinal-librarian, omegafinal-training-director.
- Read-only bank trios (9+2): csob-sk-{bank,edge,rail}, efg-lu-{bank,edge,rail},
  sgbd-bh-{bank,edge,rail}, automation-architect, smart-contract-auditor.

## AGENTS.md citations

- Tool Access Summary `AGENTS.md:360-399`; Authorized Graph Subscription Managers
  `:401-415`; Authorized Consumer Agents `:417-436` (~13); Peek-Lock Discipline
  `:438-450`; Authorized Go-Live `:454-474` (matches 6 manifests exactly).

## Outstanding verification items (owner-facing)

- Align manifest wildcard grants with AGENTS.md authorized lists OR amend the
  authorized lists — gated governance decision, needs explicit owner call.
- Verify exact `tools:` lines of the 9 bank-trio manifests + automation-architect /
  smart-contract-auditor (narrower eventbus grants — peek/publish only).
- `settlement-mcp/*` appears 99 times across 70 files — per-file recount needed
  if exact per-agent grant audit is required.
