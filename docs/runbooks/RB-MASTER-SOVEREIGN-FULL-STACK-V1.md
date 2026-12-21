# RB-MASTER-SOVEREIGN-FULL-STACK-V1

> **CANONICAL MASTER SOVEREIGN RUNBOOK** — the single source of truth that consolidates all prior KoreNet runbooks into one.

| Field | Value |
|---|---|
| **Runbook ID** | `RB-MASTER-SOVEREIGN-FULL-STACK-V1` |
| **Confirmation phrase** | `CONFIRM RUNBOOK EXECUTION: RB-MASTER-SOVEREIGN-FULL-STACK-V1` |
| **Mode** | `shadowMode` |
| **executeMode** | `false` |
| **armed** | `false` |
| **Phase 23 (GO-LIVE / arming)** | **NOT EXECUTED, NOT IMPLIED** |
| **Doctrine** | Fail-closed · Fabric-first (no direct DB writes) · EventBus-required · correlationId on every output |
| **Status** | `REGISTERED_READY_FOR_SHADOW` |
| **Version** | 1.0.0 |

---

## 0. SHADOW-MODE CONTRACT (NON-NEGOTIABLE)

This runbook is **declarative and observational only**. It performs **no irreversible action**, generates **no arming**, and **never** triggers Phase 23. Any consumer that attempts to execute it MUST:

1. Refuse unless `executeMode == true` **and** an explicit, exact confirmation phrase is supplied to the gated runbook executor. *(mandatory: AGENTS.md confirmation gate; role: human operator; resume automation: never.)*
2. Pass the PNR preflight gate (`state == "Armed"` and `killSwitchArmed == false`). In shadow mode the preflight is **read-only**; arming is out of scope.
3. Route every output through the EventBus with a `correlationId` and `causationId`.
4. Never write directly to any database — all persistence is Fabric-first via `fabric.execute` / `fabric.postgresExecute`.
5. Fail closed on any validation, signature, or preflight error.

> Shadow execution produces **evidence artifacts only** (see `evidence/`). It does not move money, mint tokens, change ledger state, or arm any kill-switch.

---

## SECTION A — GAP RESOLUTION

Resolved against a grounded codebase audit (8/9 subsystems exist; KCM1 does not).

| Gap | Resolution | Status |
|---|---|---|
| Master Control Plane registry incomplete | Added 5 subsystems to `KoreNet.API/Fleet/fleet-sovereign-control-planes.json` (cards, crypto×2, governance, crm, ncd) → 27 control planes | ✅ RESOLVED (code) |
| Cards not orchestrated | `cardportal` control-plane entry added | ✅ RESOLVED |
| Crypto not orchestrated | `blockchain-orchestration` + `bitcoin-service` entries added | ✅ RESOLVED |
| Governance not orchestrated | `governance-engine` entry added | ✅ RESOLVED |
| CRM not orchestrated | `crm-portal` entry added | ✅ RESOLVED |
| NCD not orchestrated | `ncd-portal` entry added | ✅ RESOLVED |
| KCM1 core | **Does not exist as an internal subsystem.** Specified here as a 6-layer stack (Section G) for future build. | ⚠️ `SOURCE_GAP` |
| Trading platform | Exchange services exist (Binance/Kraken/OKX in `KoreNet.API/Program.cs`); no unified matching/orchestration module | ⚠️ `SOURCE_GAP` (partial) |
| Adapters / Guy components / crypto stack / UX / evidence / registration | Catalogued + templated under `evidence/`, `interfaces/`, `registration/` | ✅ RESOLVED (artifacts) |

### SOURCE_GAP
- **KCM1**: no internal `KCM`/`KCM1` module or service exists (only an external bank SWIFT code in config data). The 6-layer KCM1 spec in Section G is a **forward design**, not a discovered implementation.
- **Trading Platform**: only per-exchange crypto trading services are registered; there is **no** unified order-intake → matching → settlement-bridge module. Section H is a **forward design**.

---

## SECTION B — CONTROL PLANES (FULL)

All planes the master orchestration is aware of (`FleetSovereignStackOrchestrationService` + `fleet-sovereign-control-planes.json`, 27 entries):

| Plane | Members |
|---|---|
| Master Control Plane | `mcp-control-plane`, `mcp-korenet` |
| Governance | `governance-engine` *(new)* |
| Enforcement | `sentinel-core/api/enforce/omniview/live-monitor`, `gbcc-authority/ops`, `kors-pnr` |
| Runtime | `korenet-api-fleet`, `mcp-runbook` |
| EventBus | `service-bus`, `event-hub` |
| Communications | `microsoft-graph`, `teams-integration`, `msteams-gateway` |
| Fleet / Agents | `korenet-api-fleet`, `copilot-agents` |
| Mesh Transport | ApiKoreMesh (Section C/D) |
| UX / Cards | `cardportal` *(new)* |
| Crypto / Settlement | `blockchain-orchestration` *(new)*, `bitcoin-service` *(new)*, `mcp-settlement`, `mcp-payments` |
| CRM | `crm-portal` *(new)* |
| NCD | `ncd-portal` *(new)* |
| Fabric | `mcp-fabric` |

Shadow output: a health/liveness probe of every plane → `MASTER_CONTROL_PLANE_HEALTH_TEMPLATE.md`.

---

## SECTION C — FULL MESH WIRE-UP

| Component | Role | Shadow output |
|---|---|---|
| PeerGraph | Peer adjacency + identity map | topology graph |
| GossipProtocol | Anti-entropy state dissemination | convergence metrics |
| MTLSHandshake | Mutual-TLS peer attestation | MTLS attestation record |
| MeshTelemetry | Latency / loss / throughput per edge | liveness matrix |
| RouteTable | Corridor → next-hop routing | route dump |
| IngressThrottle | Rate-limit / backpressure | throttle posture |

Outputs: **topology**, **liveness**, **MTLS attestation** → `FULL_MESH_WIREUP_TEMPLATE.md`.

---

## SECTION D — NETWORK ADAPTERS (CANONICAL)

| Adapter Module | Purpose |
|---|---|
| `ApiKoreMesh.Module` | Mesh transport / service discovery |
| `SwiftGateway.Module` | SWIFT MT/MX gateway |
| `KoreISO20022.Module` | ISO 20022 pacs/camt/pain |
| `KoreBridge.Module` | Cross-rail bridge |
| `RTGSConnector.Module` | RTGS connector |
| `MessagingRail.Adapters.Module` | ACH, RTGS, PASA, FIX, FpML, CardSettlement, **SEPA, Fedwire, CHAPS, PayShap** (10 adapters) |
| `AzureEventGrid.Integration.Module` | Event Grid ingress/egress |
| `SignalR.Integration.Module` | Realtime push (`/chatHub`) |

Full catalogue → `NETWORK_ADAPTERS_CATALOGUE.md`.

---

## SECTION E — GUY COMPONENTS

Registered in `GUY_COMPONENTS_REGISTER.md` (exact paths): banking (swift/wise/webhooks/router/failover), core (eventbus/ledger/settlement), agents (orchestrator/self_heal), iso20022 (validator/parser), proof (hash/legal.finality), compliance (preclearance/anomaly_ai), dashboards (ui.jsx), teams (notify).

---

## SECTION F — CRYPTO / TOKEN / SOVEREIGN ITEMS

`CRYPTO_TOKEN_STACK`: Token Lifecycle · Settlement Tokens (UV, M1) · Chain Anchoring (KoreChain) · Hash Linking · Proof-of-Settlement · Reconciliation. Evidence artefact types: MT103, MT950, GPI trackers, UETR, token reconciliation, KoreChain anchors, settlement tokens, hash linkage → `CRYPTO_TOKEN_STACK_REGISTER.md`.

---

## SECTION G — KCM1 CORE (6-LAYER — `SOURCE_GAP`, forward design)

| Layer | Name | Responsibility |
|---|---|---|
| 0 | Account Validation | KYC/IBAN/BIC + SSI validation; fail-closed on mismatch |
| 1 | Settlement Posting | Post settlement intent (shadow: no movement) |
| 2 | Ledger Posting | Double-entry journal (Fabric-first) |
| 3 | Merge & Reconcile | Nostro/UETR correlation + break detection |
| 4 | Payment Execution | Rail dispatch via MessagingRail adapters (gated) |
| 5 | Product Integration | Cards / NCD / CRM / trading product hooks |

---

## SECTION H — TRADING PLATFORM (`SOURCE_GAP`, forward design)

order intake → liquidity routing → bank/rail selection → ISO 20022 creation → execution → settlement bridge → reconciliation.

---

## SECTION I — CARDS & ISSUING

KoreOne card model · physical + virtual · authorisation · settlement linkage · fraud + compliance overlay → `CARDS_AND_ISSUING_REGISTER.md` + `RESPONSIVE_CARD_CATALOGUE.json`.

---

## SECTION J — UX, INTERFACES, SCREENS

- **Screens**: Master Control Plane Dashboard, Settlement, Trading, Card Management Portal, Compliance Console, Mesh Status Panel → `UX_SCREEN_SPEC.md`.
- **Toggles**: shadowMode, failClosed, killSwitch, atomicSettlement, autoFailover, selfHealing, cardAuthorisation, tradingExecution, meshRouting → `SYSTEM_TOGGLES_MATRIX.md`.
- **Cards**: Master Control Status, Settlement Status, Bank Routing, Error, Incident Alert → `interfaces/TEAMS_CARDS_SPEC.json`.
- **Dashboards**: Teams + Web, correlationId visible everywhere, real-time state → `interfaces/DASHBOARD_LAYOUTS.md`, `interfaces/CONTROL_PLANE_UI_MAP.md`.

---

## SECTION K & L — MANUALS

`USER_MANUAL.md` (read dashboards, interpret cards, trace UETR/hashes, monitor settlement, use toggles read-only) and `OPERATOR_GUIDE.md` (run shadow execution, validate readiness, interpret EventBus, verify tokens/settlement, incident response, quorum escalation).

---

## SECTION M — EVENTBUS + REGISTRATION

Events emitted on registration: `quest-decision-log`, `quest-campaign-events`. Every envelope carries `correlationId`, `causationId`, `runbookId`, `mode: shadowMode`, `armed: false` → `registration/RUNBOOK_EVENTBUS_MESSAGES.json`, `registration/RUNBOOK_REGISTRATION_ENVELOPE.json`, `registration/KORECHAIN_DECISION_ENVELOPE.json`.

---

## SECTION N — EXECUTION LOAD (SHADOW ONLY)

See `RB-MASTER-SOVEREIGN-FULL-STACK-V1.yaml` for the declarative phase list. **No irreversible actions. No arming. Phase 23 absent.**

---

## SECTION O — FINAL VALIDATION

- ✅ Exactly one canonical runbook (`RB-MASTER-SOVEREIGN-FULL-STACK-V1`).
- ✅ All control planes present (27).
- ✅ All canonical adapters listed.
- ✅ All Guy components registered.
- ✅ Crypto/token stack included.
- ✅ UX layer complete (screens/toggles/cards/dashboards).
- ✅ User manual + operator guide present.
- ✅ Registration artefacts generated.
- ✅ `armed = false`, `executeMode = false`, Phase 23 absent.

**RUNBOOK_STATUS = REGISTERED_READY_FOR_SHADOW**
**ARMED = false**
