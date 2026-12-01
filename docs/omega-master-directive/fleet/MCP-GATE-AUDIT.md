# MCP Gate Audit — Agent Tool Grants vs AGENTS.md Authorization Lists

Read-only audit of `.github/agents/*.agent.md` (70 manifests), `config/fleet/mcp-hub.json`, and the AGENTS.md authorization sections (Tool Access Summary, Authorized Consumer/Graph-Subscription/Go-Live/GitHub/Fleet-Topology/KoreOracle/Azure-SQL/Devin agent lists, MCP Hub). No files were modified except this report.

## Prior-finding verification

| Prior finding | Status |
|---|---|
| sovereign-gateway `tier: Read` in mcp-hub.json despite state-changing `nodedesk.usettl_admit` / `nodedesk.crossing_create` | **FIXED** — `config/fleet/mcp-hub.json` line 56 is now `"tier": "WriteGated"` with note "tier corrected Read→WriteGated 2026-11-22 (orchestrator evidence: SURFACE-AGENTS)". |
| 59 manifests declare `eventbus-mcp/*` | **CONFIRMED** — exactly 59 manifests still hold the wildcard (11 further manifests hold narrow `eventbus_peek`/`eventbus_publish` grants only). |
| 44 manifests declare `kubernetes/*` | **CONFIRMED** — 44 manifests. |
| 53 manifests declare `runbook-mcp/*` | **CONFIRMED** — 53 manifests (informational only: runbook execution is gated for all agents by confirmation phrase + PNR preflight; AGENTS.md defines no per-agent runbook list). |

## EventBus lifecycle ops — `eventbus-mcp/*` wildcard includes eventbus_receive/complete/abandon/deadletter — 45 violating manifest(s)

Authorized: Authorized Consumer Agents (14): `sovereign-cloud`, `copilot-prime`, `sentinel`, `the-scribe`, `the-commander`, `admiral-togo`, `hachiko`, `mass`, `inspector-gadget`, `korenet-fleet`, `autonomous-operator`, `omegafinal-certification-authority`, `omegafinal-librarian`, `omegafinal-training-director`.

| Agent | Grant in manifest | Violation |
|---|---|---|
| `ananzi` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `anna` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `benjii-prime` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bob-the-builder` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bryan-fury` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `builder-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bunny` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-balto` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-benton` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `chain-index-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `corridor-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `deployer-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `emperor-satoshi` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `eternal-dragon-kingdom` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `frontliners` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `graph-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hardkore-team` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hummingbird` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hydration-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-force` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-hand` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `king-kong` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `kore-ops-01` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koredoctor` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korehq` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koremesh` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `krypto` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lex` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `liquidity-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `liquidity-oracle-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci-codex` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lord-vader` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `morrison` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `orchestrator` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `quantum-satellite-mesh` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `settlement-reconciliation-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sniff-sniff` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-dominatrix` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-jurist` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-oracle` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-tart` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `tokoloshe` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `topology-agent` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |
| `worker-swarm` | `eventbus-mcp/*` | grant exceeds AGENTS.md authorized list |

## Graph subscription writes — `graph-mcp/*` wildcard includes msgraph_subscribeToChannel/subscribeToOpsMailbox/renewSubscription/deleteSubscription — 48 violating manifest(s)

Authorized: Authorized Graph Subscription Managers (9): `sovereign-cloud`, `copilot-prime`, `the-commander`, `sentinel`, `koremesh`, `autonomous-operator`, `omegafinal-certification-authority`, `omegafinal-librarian`, `omegafinal-training-director`.

| Agent | Grant in manifest | Violation |
|---|---|---|
| `admiral-togo` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `ananzi` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `anna` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `benjii-prime` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bob-the-builder` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bryan-fury` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bunny` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-balto` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-benton` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `chain-index-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `corridor-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `deployer-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `emperor-satoshi` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `eternal-dragon-kingdom` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `frontliners` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `graph-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hachiko` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hardkore-team` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hummingbird` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hydration-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `inspector-gadget` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-force` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-hand` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `king-kong` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `kore-ops-01` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koredoctor` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korehq` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korenet-fleet` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `krypto` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lex` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `liquidity-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `liquidity-oracle-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci-codex` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lord-vader` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `mass` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `morrison` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `orchestrator` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `quantum-satellite-mesh` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `settlement-reconciliation-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sniff-sniff` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-dominatrix` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-jurist` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-oracle` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-scribe` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-tart` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `tokoloshe` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |
| `topology-agent` | `graph-mcp/*` | grant exceeds AGENTS.md authorized list |

## Devin gated writes — `devin-mcp/*` includes devin_createSession/devin_postMessage — 36 violating manifest(s)

Authorized: Authorized Devin Automation Agents (7): `sovereign-cloud`, `copilot-prime`, `benjii-prime`, `bob-the-builder`, `bryan-fury`, `emperor-satoshi`, `livinci-codex`.

| Agent | Grant in manifest | Violation |
|---|---|---|
| `admiral-togo` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `ananzi` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `anna` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `autonomous-operator` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bunny` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-balto` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-benton` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `eternal-dragon-kingdom` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `frontliners` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hachiko` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hardkore-team` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hummingbird` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `inspector-gadget` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-force` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-hand` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `king-kong` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `kore-ops-01` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koredoctor` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korehq` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koremesh` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korenet-fleet` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `krypto` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lex` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lord-vader` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `mass` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `morrison` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `quantum-satellite-mesh` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sentinel` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-commander` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-dominatrix` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-jurist` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-oracle` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-scribe` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-tart` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |
| `tokoloshe` | `devin-mcp/*` | grant exceeds AGENTS.md authorized list |

## KoreOracle consumer tools — `koreoracle-mcp/*` (AGENTS.md: consumers must be listed; all other agents need a separate PR) — 38 violating manifest(s)

Authorized: Authorized KoreOracle Consumer Agents (15): `sovereign-cloud`, `copilot-prime`, `the-oracle`, `sentinel`, `admiral-togo`, `lord-vader`, `captain-balto`, `the-commander`, `korenet-fleet`, `inspector-gadget`, `the-scribe`, `the-tart`, `livinci-codex`, `benjii-prime`, `autonomous-operator`.

| Agent | Grant in manifest | Violation |
|---|---|---|
| `ananzi` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `anna` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bob-the-builder` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bryan-fury` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bunny` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-benton` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `chain-index-agent` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `corridor-agent` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `csob-sk-bank` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `csob-sk-rail` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `efg-lu-bank` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `efg-lu-rail` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `emperor-satoshi` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `eternal-dragon-kingdom` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `frontliners` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hachiko` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hardkore-team` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hummingbird` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-force` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-hand` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `king-kong` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `kore-ops-01` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koredoctor` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korehq` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koremesh` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `krypto` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lex` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `liquidity-oracle-agent` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `mass` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `morrison` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `quantum-satellite-mesh` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sgbd-bh-bank` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sgbd-bh-rail` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sniff-sniff` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-dominatrix` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-jurist` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |
| `tokoloshe` | `koreoracle-mcp/*` | grant exceeds AGENTS.md authorized list |

## GitHub gated write — `github-mcp/*` includes github_commentOnIssue (reads are fleet-wide via meshVisibility) — 42 violating manifest(s)

Authorized: Authorized GitHub Write Agents (3): benjii-prime, the-scribe, inspector-gadget.

| Agent | Grant in manifest | Violation |
|---|---|---|
| `admiral-togo` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `ananzi` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `anna` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `autonomous-operator` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bob-the-builder` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bryan-fury` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `builder-agent` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bunny` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-balto` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-benton` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `copilot-prime` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `emperor-satoshi` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `eternal-dragon-kingdom` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `frontliners` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hachiko` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hardkore-team` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hummingbird` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-force` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-hand` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `king-kong` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `kore-ops-01` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koredoctor` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korehq` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koremesh` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korenet-fleet` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `krypto` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lex` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci-codex` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lord-vader` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `mass` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `morrison` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `quantum-satellite-mesh` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sentinel` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sovereign-cloud` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-commander` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-dominatrix` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-jurist` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-oracle` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-tart` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `tokoloshe` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |
| `worker-swarm` | `github-mcp/*` | grant exceeds AGENTS.md authorized list |

## Fleet topology/heartbeat reads — `korenet-mcp/*` wildcard can reach korenet_getFleetTopology / korenet_getAgentHeartbeats — 35 violating manifest(s)

Authorized: Fleet Topology/Heartbeat authorized agents (11): `sovereign-cloud`, `copilot-prime`, `sentinel`, `the-commander`, `the-scribe`, `admiral-togo`, `hachiko`, `mass`, `inspector-gadget`, `korenet-fleet`, `autonomous-operator` (note: restriction attaches to the two tools; wildcard grant includes them).

| Agent | Grant in manifest | Violation |
|---|---|---|
| `ananzi` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `anna` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `benjii-prime` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bob-the-builder` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bryan-fury` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `bunny` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-balto` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `captain-benton` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `emperor-satoshi` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `eternal-dragon-kingdom` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `frontliners` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `graph-agent` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hardkore-team` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `hummingbird` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-force` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `invisible-hand` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `king-kong` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `kore-ops-01` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koredoctor` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `korehq` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `koremesh` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `krypto` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lex` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci-codex` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `livinci` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `lord-vader` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `morrison` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `quantum-satellite-mesh` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `settlement-reconciliation-agent` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `sniff-sniff` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-dominatrix` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-jurist` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-oracle` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `the-tart` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |
| `tokoloshe` | `korenet-mcp/*` | grant exceeds AGENTS.md authorized list |

## Go-Live tools — `golive-mcp/*` (golive_getGoLiveReadiness/getDeploymentStatus/getRolloutHealth reads + proposeRolloutRunbook) — 0 violating manifest(s)

Authorized: Authorized Go-Live Orchestration Agents (6): `sovereign-cloud`, `copilot-prime`, `the-commander`, `benjii-prime`, `bob-the-builder`, `autonomous-operator`.

_No violations._

## Kubernetes direct workload actions — universal DO NOT ("Do not take actions on Kubernetes workloads directly (no kubectl exec)") — 44 violating manifest(s)

Authorized: NONE — prohibited for every agent.

| Agent | Grant in manifest | Violation |
|---|---|---|
| `admiral-togo` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `ananzi` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `anna` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `autonomous-operator` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `benjii-prime` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `bob-the-builder` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `bryan-fury` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `bunny` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `captain-balto` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `captain-benton` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `copilot-prime` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `emperor-satoshi` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `eternal-dragon-kingdom` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `frontliners` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `graph-agent` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `hachiko` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `hardkore-team` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `hummingbird` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `inspector-gadget` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `invisible-force` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `invisible-hand` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `king-kong` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `kore-ops-01` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `koredoctor` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `korehq` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `koremesh` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `korenet-fleet` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `krypto` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `lex` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `livinci-codex` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `livinci` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `lord-vader` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `mass` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `morrison` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `quantum-satellite-mesh` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `sentinel` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `sovereign-cloud` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `the-commander` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `the-dominatrix` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `the-jurist` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `the-oracle` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `the-scribe` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `the-tart` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |
| `tokoloshe` | `kubernetes/*` | grant exceeds AGENTS.md authorized list |

**Total manifest-level grant violations: 288** (a manifest can appear under several surfaces).

## Informational / watch items (not counted as list violations)

- `runbook-mcp/*` — 53 manifests. Gated universally by `CONFIRM RUNBOOK EXECUTION:` + PNR preflight; no per-agent list exists in AGENTS.md.
- `fabric-proxy-mcp/*` — 64 manifests. Hub tier WriteGated; AGENTS.md defines no per-agent fabric-proxy list (all governed mesh writes route here).
- Narrow `eventbus-mcp/eventbus_peek` + `eventbus_publish` grants — 11 manifests (automation-architect, smart-contract-auditor, csob-sk-bank/edge/rail, efg-lu-bank/edge/rail, sgbd-bh-bank/edge/rail). `eventbus_peek` is a READ; `eventbus_publish` is WRITE but the Tool Access Summary restricts it only to "audit/alert events" with no agent list — no violation, but publish breadth is worth an owner look.
- Narrow `graph-mcp/msgraph_listSubscriptions` + `msgraph_postTeamsMessage` grants — 9 bank/edge/rail manifests. `postTeamsMessage` is allowed for all agents; `listSubscriptions` is a READ. Only subscribe/renew/delete are manager-gated and these manifests do not grant them.
- `servicebus-mcp/*` — 41 manifests. **This surface is absent from `config/fleet/mcp-hub.json` and from the AGENTS.md Tool Access Summary** — an undocumented direct-Service-Bus grant surface; recommend registering it in the hub or removing the grants.
- `postgres-mcp/*` — 59 manifests. AGENTS.md states PostgreSQL is **retired** (epic #7978), replaced by Azure SQL (`sql-mcp` / `fabric-proxy`). These are stale grants to a dead surface.
- `sql-mcp/*` — 5 manifests (automation-architect, smart-contract-auditor, omegafinal trio). Azure SQL reads are mesh-visible to ALL agents — compliant.
- Brain-layer servers (`memory-mcp`, `presence-mcp`, `intent-mcp`, `coordinator-mcp`, `dream-mcp`, `genesis-mcp`, `knowledge-graph-mcp`, `simulation-mcp`, `economic-brain-mcp`, `sovereign-signing-mcp` + `-local` variants, `vectormesh-mcp`) — ~43–65 manifests each. AGENTS.md tool-posture summary defines no per-agent restriction. Hub tier is WriteGated for all of these except `economic-brain` and `simulation` (see hub errors). `sovereign-signing-mcp` (CRITICAL: sign_lick/sign_hybrid, Key Vault-backed) is granted to ~43 manifests — no AGENTS.md agent list exists, but the breadth deserves owner confirmation.
- Additional GitHub namespaces `github/*` (43 manifests) and `io.github.github/github-mcp-server/*` (42 manifests) — could not be resolved to a documented server in AGENTS.md/hub; if either fronts `commentOnIssue`-equivalent writes, the same 42-agent over-grant applies. Recommend confirming which server these namespaces bind.

## MCP hub tier audit (`config/fleet/mcp-hub.json`)

| Server key | tier | Finding |
|---|---|---|
| sovereign-gateway | WriteGated | **Corrected** (was Read) — now matches its state-changing nodedesk.usettl_admit / nodedesk.crossing_create + korenet.mcp_call surface. |
| economic-brain | **Read** | **MISCLASSIFIED** — AGENTS.md tool-posture summary lists WRITE `econ_recordSignal` (persists analyses). Should be WriteGated. |
| simulation | **Read** | **MISCLASSIFIED** — lists WRITE `sim_defineScenario` / `sim_run` (scenario + run persistence). Should be WriteGated. |
| atomic-settlement | Read | Watch — name implies settlement execution; description asserts read-only. Verify the served tool list has no state-changing tool. |
| escrow-smart-contracts | Read | Watch — same caveat; confirm no contract-write capability is served at Read tier. |
| benjii-controlplane | Read | Watch — "governed orchestration" control plane visible fleet-wide at Read tier; confirm no arm/gate mutation tools are served. |
| apex-elite | Read | Watch — "master control plane" at Read tier; same verification needed. |
| korenet-platform | Read | Watch — exposes "governed agent registry / Tool Hub / MCP catalogue"; confirm registry mutations are not served at Read tier. |
| eventbus, graph, runbook, github, fabric-proxy, devin, logicapps, skills, testing, vectormesh, memory, presence, knowledge-graph, intent, coordinator, dream, genesis | WriteGated | Consistent with their gated-write descriptions. |
| All remaining servers (korenet, payments, bank, settlement, ull, koreoracle-mcp, postgres, verification, control-plane, mcp-control-plane, koreoracle, sentinel, pnr, fleet-topology, eternal-gateway, fastpass, swiftnet, koreops, gbcc, watchdog, kors) | Read | Consistent with read-only/health-status descriptions. |

**Hub tier errors: 2 confirmed misclassifications (economic-brain, simulation); 5 watch items requiring tool-level verification.**

## Method note

Manifests declare tools in YAML frontmatter `tools:` as `server-prefix/*` wildcards or `server-prefix/tool` entries. A wildcard over a server whose toolset includes gated tools was counted as exceeding the authorized list (same standard as the prior eventbus finding). Where AGENTS.md defines no per-agent list for a surface, grants were treated as informational rather than violations. `korenet-mcp/*` was used as the carrier for the two restricted fleet-topology/heartbeat reads because no manifest declares those tools by name and `korenet-mcp` is the KoreNet observability MCP that exposes the `korenet_get*` family.
