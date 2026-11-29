# W3 — MCP Hub Tier Verification (2026-11-24)

Scope: `config/fleet/mcp-hub.json` — the 2 confirmed misclassifications from
`MCP-GATE-AUDIT.md` (economic-brain, simulation) plus the 5 watch items
(atomic-settlement, escrow-smart-contracts, benjii-controlplane, apex-elite,
korenet-platform). Tool surfaces verified against server source. No agent
manifests touched; the 288 grant violations remain owner-gated and out of scope.

Method note: hub `tier` describes the surface **the gateway serves**, not the
upstream service's full API. For `kind: "ControlPlane"` the gateway
(`KoreNet.API/Services/Gateway/SovereignGatewayService.cs`) exposes only
`GET {baseUrl}{statusPath}` via `ControlPlaneGatewayController.Status`
(`KoreNet.API/Controllers/SovereignGatewayControllers.cs:76-83`). `PostAsync`
is only invoked for `vectormesh` (`/api/memory/retrieve|write`) and for
`kind: "Mcp"` JSON-RPC invoke (`/api/v1/mcp/{server}/invoke`, line 285-293);
a JSON-RPC POST to a ControlPlane base root lands on a non-MCP route and 404/405s
(verified fallthrough in each host). So upstream write endpoints on a
ControlPlane-kind entry are **not served** through the hub surface.

## Verdicts

| Server | Kind | Served surface | Verdict | Change |
|---|---|---|---|---|
| economic-brain | Mcp | `Tools/mcp-economic-brain-server/src/index.ts` | **WriteGated** — `econ_recordSignal` does `INSERT INTO signals` via `runWrite` (L231-236); `econ_analyzeLiquidity`/`econ_simulatePolicy`/`econ_optimizeCapital`/`econ_reasonCorridor` each `INSERT INTO analyses` + `publishEconEvent` (L298-303, 337-342, 389-390, 422-423). Reads: `econ_getSignals`, `econ_getAnalyses`. | tier Read→WriteGated; dated correction note appended to description |
| simulation | Mcp | `Tools/mcp-simulation-server/src/index.ts` | **WriteGated** — `sim_defineScenario` upserts into scenarios via `withTxn` INSERT…ON CONFLICT (L160-166) + publishes `SIM_SCENARIO_DEFINED`; `sim_run` INSERTs into runs (L190-195) + publishes `SIM_RUN`. Reads/compute: `sim_runAdHoc`, `sim_compare`, `sim_getScenario`, `sim_listScenarios`, `sim_getRuns`. | tier Read→WriteGated; dated correction note appended |
| atomic-settlement | Mcp | `Tools/mcp-atomic-settlement-server/src/index.ts` | **Read confirmed** — all tools are GET reads (`getMetrics`, `getCrossIntegrationStatus`, `getDocumentStatus`, `getRuntimeEndpoint`, `getSwap`, `getActiveSwaps`, `getAtomicModuleHealth`); `atomicSettlement_proposeRunbook` (L180-202) returns a gated runbook *proposal object* only — "does not execute anything". | none (tier stays Read); verification note added to description |
| escrow-smart-contracts | Mcp | `Tools/mcp-escrow-smart-contracts-server/src/index.ts` | **Read confirmed** — every tool is a READ-ONLY GET proxy or static posture (`escrow_getContractStatus/ListContractStatuses/Metrics/Escrow/Stats/AuditTrail/SettlementPreview/monitorSettlement/RuntimeEndpoint/AnchoringPolicy`, L95-233); `getAnchoringPolicy` explicitly returns `writeOperations: 'not exposed by this MCP server'`. | none; verification note added |
| benjii-controlplane | ControlPlane | `Tools/benjii-controlplane/src/host/httpServer.ts` | **Read confirmed (hub surface)** — upstream does expose gated writes: `POST /api/v1/controlplane/memory/remember` (LICK-seal required, L482-513), `governance/override` (privileged+LICK+audited, L400-428), `governance/incidents`, `compliance/evidence/packs` (201 WORM pack), `/api/messages` (router). None are reachable via the gateway, which serves only `GET /health` for this key. | none; verification note added |
| apex-elite | ControlPlane | `services/apex-elite-console/apex_elite_control_plane.py` | **Read confirmed (hub surface)** — upstream exposes many gated POST mutations under `/api/apex-elite/*` (toggles, bank-rail corridors/connectors, trading/crypto toggles, teams send, signalr broadcast, eventbus publish, fabric execute, payments types, L3425-3574+) behind a fail-closed `_apex_elite_write_gate` requiring a service key (L3318-3378). Gateway serves only `GET /health`. | none; verification note added |
| korenet-platform | ControlPlane | `KoreNet.Platform/Hosting/PlatformEndpoints.cs` | **Read confirmed (hub surface)** — upstream exposes real mutations: toolhub `register`/`enable`/`disable`/`rollback`/`promote`/`feature`/`DELETE tools/{tool}` (L47-134), `orchestrations/run` (L157), `approvals/approve|reject` (L193-204), `agents/register`/`DELETE agents/{id}` (L229-249). Gateway serves only `GET /health`; `POST /` returns 404. | none; verification note added |

## Changes made

- `config/fleet/mcp-hub.json`
  - `economic-brain`: `"tier": "Read"` → `"WriteGated"`; description now lists the
    write tools and carries `tier corrected Read→WriteGated 2026-11-24`.
  - `simulation`: `"tier": "Read"` → `"WriteGated"`; same correction note.
  - `atomic-settlement`, `escrow-smart-contracts`, `benjii-controlplane`,
    `apex-elite`, `korenet-platform`: tier unchanged (`Read`); dated
    verification notes appended to descriptions recording the evidence above.
- JSON validated: `python -c "import json; json.load(...)"` — parses, 46 servers.

## Residual risk / notes for owner

- The three ControlPlane entries stay `Read` **because the gateway never proxies
  their mutating endpoints**. If any future change lets `PostAsync` (or a new
  route) reach arbitrary upstream paths on ControlPlane keys, benjii-controlplane,
  korenet-platform and apex-elite all have live write surfaces and must be
  re-tiered to WriteGated at that point.
- `McpGatewayController.Invoke` does not restrict `server` to `kind: "Mcp"`;
  today it is harmless for ControlPlane keys (JSON-RPC POST to a REST root →
  404/405) but is a latent footgun worth an owner decision.
- `econ_recordSignal`/analysis persistence and sim scenario/run persistence are
  shadow-mode DB writes, not money movement — WriteGated is the correct tier
  (explicit grant + state-change gate), not a stronger classification.
