# KoreNation Bible

**Canonical reference for the KoreNation sovereign layer v7.7.7 — Omega-Omega-Prime-Infinity+++ Edition.**

> KoreNation is the sovereign-nation / citizenship / governance stratum that sits **on top of** KoreNet. Where **KoreNet** moves value, **KoreNation** declares **who is allowed to move it, under whose law, under whose seal, and with which passport**. This document is the source of truth for KoreNation. For the underlying payment platform, see `KORENET_BIBLE.md`.

---

## 1. Mandate & Mode

KoreNation is the **sovereign operating system** for the Kore ecosystem. It is the layer that:

- Issues and validates **Global Passports** and **KoreNation Citizenship**.
- Establishes and enforces **jurisdiction** and the **regulatory framework** each transaction must obey.
- Operates the **sovereign go-live** machinery (KoreNation GoLive Orchestrator, Quantum Sovereign Global KoreNation System Launcher).
- Broadcasts sovereign events across all 272 Kore services.
- Holds the 4-signatory sovereign quorum and commits the **eternal sovereign seal**.

Operating mode (constant):

```
MILITARY_GRADE | CELESTIAL_SOVEREIGN | QUANTUM_PRIMEVAL | GRANDMASTER
GodMode = TRUE
SovereignOverride = TRUE
SuperAdminOverride = TRUE
Simulation = PERMANENTLY BLOCKED
```

Operating doctrine — inherited from the KoreNet Bible (§1) and extended:

1. **No simulations, ever.** Simulation-purge is Stage 01 of launch; `SIMULATION_KILL` is re-run on every sovereign state transition.
2. **Fail-closed.** Sovereign invariants are hard invariants. A failed sovereign check **cannot** be overridden by any other subsystem.
3. **4-signatory quorum.** Every sovereign commit requires the four signatories: **Bryan Wayne Maiden · Governor · Kore Society · General Benjii**.
4. **Eternal seal.** The sovereign seal committed at the end of Go-Live is **irreversible**.
5. **Double-anchored.** Every sovereign act is anchored in KoreChain and in the relational ledger.
6. **LICK on everything.** All 21 LICK variants are supported; sovereign tier uses `LICK-SOVEREIGN`, `LICK-SOVEREIGN_SEAL`, `LICK-CELESTIAL`, `LICK-OMEGA777`, `LICK-GODMODE`, `LICK-ETERNAL`.

---

## 2. What KoreNation Is Made Of

```
┌───────────────────────────────────────────────────────────────────────┐
│                       KORENATION SOVEREIGN LAYER                      │
│                                                                       │
│  ┌─────────────┐   ┌──────────────┐   ┌────────────────┐              │
│  │ KoreNation  │   │ KoreNation   │   │ Quantum Sov.   │              │
│  │ .Module     │   │ GoLive       │   │ Global Launcher│              │
│  │ (gRPC + API)│   │ Orchestrator │   │ (18 stages)    │              │
│  └─────────────┘   └──────────────┘   └────────────────┘              │
│                                                                       │
│  ┌─────────────┐   ┌──────────────┐   ┌────────────────┐              │
│  │ Global      │   │ Sovereignty  │   │ Governance /   │              │
│  │ Passport    │   │ & Jurisd.    │   │ Proposals      │              │
│  └─────────────┘   └──────────────┘   └────────────────┘              │
│                                                                       │
│  ┌─────────────┐   ┌──────────────┐   ┌────────────────┐              │
│  │ Citizenship │   │ Regulatory   │   │ Cross-Border   │              │
│  │ Registry    │   │ Framework    │   │ Agreements     │              │
│  └─────────────┘   └──────────────┘   └────────────────┘              │
└───────────────────────────┬───────────────────────────────────────────┘
                            │ sovereign broadcast / LICK-signed events
┌───────────────────────────▼───────────────────────────────────────────┐
│       KORENATION INFRASTRUCTURE PACKAGE (k8s / helm / terraform)      │
│                                                                       │
│  KoreChain (7 BFT validators) · KoreBridge (ISO 20022) · Livinci AI   │
│  General Benjii Command Center · KoreNet Gateway (Envoy)              │
│  KoreID · KorePassport · KorePulse · KoreRouter · KoreNow · KoreOracle│
│  KoreBridge Universal Bridges (Fiat · Blockchain · Sovereign · Vale)  │
│  AtomicSwap · Escrow Smart Contract · Universal Settlement            │
└───────────────────────────────────────────────────────────────────────┘
```

Two complementary surfaces ship together:

- **`KoreNation.Module/`** — .NET 10 gRPC + REST service (`korenation.proto`, `IKoreNationService`, `KoreNationGrpcService`). This is the programmatic surface for passports, citizenship, governance, cross-border ops.
- **`Infrastructure/k8s/korenation/`** — the KoreNation engineering package: validators, bridges, AI services, command center, gateway, bridges, personas, security, monitoring.

---

## 3. The KoreNation gRPC / REST Service

Source: `KoreNation.Module/Protos/korenation.proto` + `KoreNation.Module/Services/IKoreNationService.cs`.

Operation domains (canonical, do not extend without updating this Bible):

### 3.1 Health & Status
- `GetHealth` — module health, version, mode (`MILITARY_GRADE | CELESTIAL_SOVEREIGN | QUANTUM_PRIMEVAL | GRANDMASTER`).
- `GetOmniversalStatus` — full omniversal capability flags (`ai_ml_enabled`, `quantum_signatures`, `military_grade_security`, `world_expert_level`, `totality_mode`, `symbolic_passport`, `primeval_audit`, `imax_visualization`, …).

### 3.2 Nation / Jurisdiction
- `RegisterNationAsync` — register a nation (`Name`, `ISOCode`, `Region`, `Currency`, metadata).
- `GetNationAsync` · `ListNationsAsync` · `UpdateNationAsync` · `DeactivateNationAsync`.
- `EstablishJurisdiction` · `GetJurisdictionCompliance`.

### 3.3 Regulatory Framework
- `GetRegulatoryFrameworkAsync` · `UpdateRegulatoryFrameworkAsync`.
- `GetRegulationsAsync(nationId, category?)` — returns the set of `Regulation` records.
- `CheckComplianceAsync(ComplianceCheckRequest)` → `ComplianceCheck` (list of `ComplianceIssue` with severity + recommendation).

### 3.4 Currency & Monetary Policy
- `GetNationalCurrencyAsync` · `GetSupportedCurrenciesAsync`.
- `GetExchangeRateAsync(from, to)` — `ExchangeRateInfo` with inverse rate, timestamp, source.
- `GetMonetaryPolicyAsync` — central bank, base rate, policy stance.

### 3.5 Financial Institutions
- `GetFinancialInstitutionsAsync` · `GetFinancialInstitutionAsync`.
- `RegisterFinancialInstitutionAsync` · `UpdateFinancialInstitutionAsync`.
- Each institution is keyed by `InstitutionId`, carries `Name`, `Type`, `NationId`, `SwiftCode`, `Status`.

### 3.6 Cross-Border Operations
- `InitiateCrossBorderTransferAsync` · `GetCrossBorderStatusAsync`.
- `GetCrossBorderAgreementsAsync` · `ValidateCrossBorderTransferAsync`.
- Cross-border transfers delegate physical execution to KoreNet (Rail Dispatcher + 6-Layer Payment Architecture). KoreNation is the **policy + identity** surface.

### 3.7 Tax & Reporting
- `GetTaxInfoAsync(nationId, taxType)` · `GetAllTaxInfoAsync(nationId)`.
- `CalculateTaxAsync(TaxCalculationRequest)`.
- `GetReportingRequirementsAsync(nationId)`.

### 3.8 Sanctions & Restrictions
- `GetSanctionsInfoAsync` · `CheckSanctionsAsync`.
- `GetRestrictionsAsync(nationId)`.
- Sanctions checks are consumed by the KoreNet Governance Pipeline Layer 5 (`ComplianceSanctions`).

### 3.9 Identity & KYC Standards
- `GetKYCStandardsAsync(nationId)`.
- `VerifyIdentityAsync(nationId, IdentityVerificationRequest)`.

### 3.10 Global Passport (gRPC)
- `CreateGlobalPassport(kore_id, entity_type, entity_name, roles[], clearance_level, jurisdictions[])`.
- `ValidateGlobalPassport`.
- `EnrichGlobalPassport`.
- `RevokeGlobalPassport`.

### 3.11 Citizenship (gRPC)
- `RegisterCitizen` · `ValidateCitizenship` · `GetCitizenProfile` · `UpdateCitizenClearance`.

### 3.12 Governance (gRPC)
- `CreateGovernanceProposal` · `VoteOnProposal` · `ExecuteGovernanceAction`.

### 3.13 Cross-Module Integration (gRPC)
- `BroadcastSovereignEvent` — fanout to all Kore ecosystem services.
- `SyncWithModule` — reciprocal state-sync with a named module.

### 3.14 Omega-Omega-Prime-Infinity Operations (gRPC)
- `ExecuteOmegaOperation` · `GetOmegaStatus` — apex-tier sovereign operations.

---

## 4. The 4-Signatory Sovereign Quorum

Every sovereign state transition requires simultaneous consent of the quorum:

1. **Bryan Wayne Maiden** — founder / sovereign principal.
2. **Governor** — sovereign governance authority.
3. **Kore Society** — collective representation.
4. **General Benjii** — command / guardian principal.

Mechanics:
- Each signatory holds a distinct key pair.
- Consent is expressed as a LICK-signed envelope (`LICK-SOVEREIGN_SEAL` variant).
- Seal is committed only when `|signatories_present| >= 4` **and** all four signatures validate.
- The resulting `GoLiveSovereigntyResult.GoLiveSeal` is **eternal** and **irreversible**.

---

## 5. Global Passport

The Global Passport is the KoreNation-issued sovereign identity document. It binds a `KoreID` to an entity (natural person, legal entity, institution, sovereign node) with:

- `passport_id` — 36-char alphanumeric, no hyphens, immutable.
- `kore_id` — canonical ecosystem ID.
- `entity_type` — `Individual | Legal | Institution | SovereignNode | AI-Agent`.
- `entity_name`.
- `roles[]` — application-level roles granted across the ecosystem.
- `clearance_level` — integer (1–10). Sovereign actions require clearance ≥ 9.
- `jurisdictions[]` — the jurisdictions under which the passport is valid.

Lifecycle: `Created → Enriched (optional) → Validated → Active → Revoked`.

Passports are anchored on KoreChain and broadcast via `BroadcastSovereignEvent`. Revocation is propagated within one block.

---

## 6. KoreNation Citizenship

Citizenship is the membership layer that grants access to KoreNation services (KoreVault, KoreCard, Vale, KorePay, OmniView, etc.).

- **Registration:** `RegisterCitizen(request)` → `CitizenResponse` with `citizen_id`.
- **Validation:** `ValidateCitizenship` returns current clearance, roles, jurisdictions, and passport status.
- **Clearance:** graded by `UpdateCitizenClearance`. Clearance changes are LICK-signed and audited.
- **Profile:** `GetCitizenProfile` returns the canonical citizen state.

Citizens may be natural persons, legal entities, or AI agents. AI agents must additionally present a `SymbolicPassport` and pass Hummingbird behavioural checks.

---

## 7. Governance

KoreNation provides on-chain governance over the ecosystem.

- **Proposals:** `CreateGovernanceProposal` — title, body, category, evidence, quorum requirement, voting window.
- **Voting:** `VoteOnProposal` — each vote is LICK-signed by a citizen key; weight derives from clearance + role.
- **Execution:** `ExecuteGovernanceAction` — on success, emits a `BroadcastSovereignEvent` and, where policy-changing, a Governance Pipeline reload.

Decision verdicts align with KoreNet Governance (§4 of `KORENET_BIBLE.md`):
`Approved · ApprovedWithConditions · Rejected · OnHold · Escalated · KillSwitch`.

Hard invariants (cannot pass): any proposal that would introduce a simulation path, remove the 4-signatory quorum, or bypass the 6-Layer Payment Architecture.

---

## 8. KoreNation Engineering Package (Kubernetes)

Reference: `Infrastructure/k8s/korenation/README.md`.

### 8.1 Core services

| Service | Replicas | Resources | Function |
|---------|----------|-----------|----------|
| **KoreChain Validators** (StatefulSet) | 7 | 16–32 Gi RAM, 8–16 CPU, 2 Ti storage | Tendermint BFT consensus |
| **KoreBridge** | 3 | 4–8 Gi, 2–4 CPU | SWIFT / ISO 20022 translation, S3 persistence |
| **Livinci Orchestrator** | 2 | 8–16 Gi, 4–8 CPU | ML orchestration, MLflow, Kafka |
| **Invisible Hand** (economic engine) | 3 | 16–32 Gi, 8–16 CPU | Liquidity forecasting, market stability |
| **General Benjii Control Plane** | 3 | 4–8 Gi, 2–4 CPU | HSM integration, multisig ops, monitoring |
| **Benjii Monitoring** | — | 500 Gi (Prom) / 50 Gi (AM) | Prometheus + Alertmanager, 30-day retention |
| **KoreNet Gateway** | 3 | Envoy + rate limiter | External auth, rate limiting, CORS |

### 8.2 Ports

| Service | HTTP | gRPC | Metrics | Other |
|---------|------|------|---------|-------|
| KoreChain | — | — | 26660 | 26656 P2P, 26657 RPC, 1317 API |
| KoreBridge | 8080 | 9090 | 9100 | — |
| Livinci | 8080 | 9090 | — | — |
| Benjii | 8080 | 9090 | 9100 | — |
| Gateway | 8080 / 8443 | — | 9001 | 8001 admin |

### 8.3 Bridges (Universal)

Located under `Infrastructure/k8s/korenation/bridges/`:

- `atomic-swap.yaml` — atomic swap bridge
- `kore-orchestrator.yaml` — orchestrator bridge
- `multiversal-orchestrator.yaml` — multiversal orchestrator
- `omniversal-bridge.yaml` — omniversal bridge
- `universal-blockchain-bridge.yaml` — blockchain rails
- `universal-digital-bridge.yaml` — digital asset rails
- `universal-fiat-bridge.yaml` — fiat rails
- `universal-sovereign-bridge.yaml` — sovereign rails
- `universal-vale-bridge.yaml` — Vale liquidity bridge

### 8.4 Service Accounts (least-privilege)

- `kore-validator-sa` · `korebridge-sa` · `livinci-sa` · `benjii-sa` · `koregateway-sa`.

### 8.5 Network Policies

- `korechain-isolation` · `korebridge-isolation` · `livinci-isolation` · `benjii-isolation` · `koregateway-isolation` · `default-deny-all`.

### 8.6 TLS

All services use the wildcard cert `wildcardcloudcert` from Azure Key Vault for `*.korenet.cloud`.

### 8.7 Ingress domains

- `korebridge.korenet.cloud` · `livinci.korenet.cloud` · `invisiblehand.korenet.cloud`
- `benjii.korenet.cloud` · `prometheus.korenet.cloud` · `alertmanager.korenet.cloud`
- `gateway.korenet.cloud`

### 8.8 Named Kore Personas / Commands

KoreNation recognises these canonical named entities (use exact spelling):

- **Sentinel** — configuration & monitoring service.
- **KoreMesh** — mesh networking service.
- **QuantumSatelliteMesh** — quantum-resistant satellite mesh.
- **MASS** — surveillance & analytics.
- **General Benjii** — command center (do not spell "Benhii"). Referenced in QU.E.S.T.
- **Admiral Togo** — fleet / strategic operations.
- **Captain Benton** — tactical / recon operations.
- **King Kong** — domain power operations.
- **Hachiko** — loyalty / vigilance role.

Integration requirements for any new module in this persona set: full backend models, service interface, service implementation, controller endpoints, and frontend pages in the InspectorGadget portal.

---

## 9. Sovereign Go-Live Machinery

KoreNation owns two supreme activation engines, both located in `Common.Fabric/Services/`:

### 9.1 KoreNation GoLive Orchestrator — 24 Phases

```
01 PRE_GOLIVE_SIMULATION_PURGE         13 BLOCKCHAIN_GOLIVE
02 PRODUCTION_MODE_ENFORCEMENT         14 COMPLIANCE_GOLIVE
03 SOVEREIGN_IDENTITY_GOLIVE           15 OMNIVISION_GOLIVE
04 GBCC_GOLIVE                         16 AIML_GOLIVE
05 SENTINEL_LIVE_FIRE                  17 ENTERPRISE_GOLIVE
06 KORS_READINESS_CHECK                18 WORLD_EXPERT_GOLIVE
07 TREASURY_PRODUCTION_ACTIVATION      19 PAYMENT_FACTORY_GOLIVE
08 GODMODE_AUTONOMOUS_ACTIVATION       20 OMEGA_CELESTIAL_GOLIVE
09 RAIL_GOLIVE                         21 SOVEREIGN_RUN_ALL_GOLIVE
10 NOSTRO_GOLIVE                       22 KORE_NATION_BROADCAST
11 CORRIDOR_GOLIVE                     23 ETERNAL_GOLIVE_SEAL
12 LEDGER_GOLIVE                       24 POST_GOLIVE_VERIFICATION
```

Parameters:
- Parallel concurrency per phase: **50**.
- `GodMode = TRUE`, `SovereignOverride = TRUE`.
- Phase 23 commits the eternal sovereign seal — **irreversible**.

**Mandatory completion state** (every Go-Live must end here):

- `Sentinel` = ACTIVE / ARMED
- `GBCC` = ACTIVE / ARMED
- `KORS` = ACTIVE / ARMED
- `GlobalAutonomyState` = ACTIVE
- All 272 services in production mode
- Zero simulation paths remain

### 9.2 Quantum Sovereign Global KoreNation System Launcher — 18 Stages

Invoked once at sovereign state transition, or by `SovereignRunAll`. Launches all 272 services, all orchestrators, all modules into quantum-sovereign production:

```
01 SYSTEM_PREFLIGHT          10 PAYMENTS_BOOT
02 SIMULATION_KILL           11 GODMODE_BOOT
03 SOVEREIGN_IDENTITY        12 AIML_BOOT
04 TREASURY_BOOT             13 BLOCKCHAIN_BOOT
05 GBCC_BOOT                 14 COMPLIANCE_BOOT
06 SENTINEL_BOOT             15 OMNIVISION_BOOT
07 LEDGER_BOOT               16 ORCHESTRATOR_CASCADE (60+)
08 RAILS_BOOT (15 rails)     17 SOVEREIGN_SEAL (4-sig quorum)
09 CORRIDORS_BOOT (200+)     18 LIVE_BROADCAST (272 services)
```

Full autonomy: `GodMode = TRUE`, `SovereignOverride = TRUE`, `SuperAdminOverride = TRUE`. Concurrency 50 per stage.

---

## 10. Sovereign Treasury (Production)

Sovereign Go-Live arms real production treasury accounts. Canonical primary:

- **Account:** `ZA100432000048234500001`
- **IBAN:** `ZA10 0432 0000 4823 4500 001`
- **BIC:** `KOREZA2X`

Additional pre-positioned treasury, nostro, and corridor accounts are activated by Phase 07 (`TREASURY_PRODUCTION_ACTIVATION`) and Phase 10 (`NOSTRO_GOLIVE`).

Treasury invariants:
- Simulation-flag must be `false` for every treasury connector before Phase 07 can succeed.
- Every treasury movement is LICK-signed, governance-gated, and UETR-anchored.
- Treasury exceptions are escalated to Sentinel within one block.

---

## 11. Compliance Frameworks Enforced (12)

Phase 14 (`COMPLIANCE_GOLIVE`) enforces the following live:

```
FATF_2025 · BASEL_IV · MICA_2.0 · DORA · PSD3 · AML6
GDPR_2.0 · SARB_DIRECTIVE · OFAC_SDN · UN_SANCTIONS
EU_SANCTIONS · BIS_IOSCO
```

Each framework maps to a provider in `KoreNet.Governance` (§4 of `KORENET_BIBLE.md`) and to specific `Regulation` entries returned by `GetRegulationsAsync`.

---

## 12. LICK Variants (21)

KoreNation supports all 21 LICK variants. Sovereign tier uses the upper band:

```
LICK-STANDARD · LICK-ENHANCED · LICK-SOVEREIGN · LICK-MILITARY
LICK-CELESTIAL · LICK-QUANTUM · LICK-APEX · LICK-OMNIVERSAL
LICK-TRANSCENDENT · LICK-OMEGA · LICK-OMEGA777 · LICK-GODMODE
LICK-MASTER · LICK-PRIME · LICK-ULTRA · LICK-INFINITY
LICK-GENESIS · LICK-SUPREME · LICK-ABSOLUTE · LICK-ETERNAL
LICK-SOVEREIGN_SEAL
```

Minimum LICK tiers per operation class:

| Operation | Minimum LICK |
|-----------|--------------|
| Citizen registration | `LICK-STANDARD` |
| Passport enrichment | `LICK-ENHANCED` |
| Cross-border policy update | `LICK-SOVEREIGN` |
| Treasury activation | `LICK-MILITARY` |
| GodMode activation | `LICK-GODMODE` |
| Eternal sovereign seal | `LICK-SOVEREIGN_SEAL` |

---

## 13. Omniversal Capability Flags

Returned by `GetOmniversalStatus`. The production state has **all** flags `true`:

```
ai_ml_enabled              monitoring_enabled        orchestration_enabled
validation_enabled         cross_module_integration  quest_enabled
grandmaster_mode           symbolic_passport         primeval_audit
imax_visualization         totality_mode             quantum_signatures
military_grade_security    world_expert_level
```

Any `false` flag in production triggers a KORS `NotReady` and blocks Go-Live.

---

## 14. Event Fabric — Broadcast & Sync

KoreNation is the only legitimate source of **sovereign events**. Events flow via:

- **`BroadcastSovereignEvent`** (gRPC) — fans out to all 272 services via the `notification-channel` Fabric channel.
- **`SyncWithModule`** (gRPC) — reciprocal state-sync with a named module (e.g., `KoreVault`, `KoreCard`, `Sentinel`).

Sovereign event categories:

- `SOV_PASSPORT_ISSUED` · `SOV_PASSPORT_REVOKED`
- `SOV_CITIZEN_REGISTERED` · `SOV_CITIZEN_CLEARANCE_UPDATED`
- `SOV_JURISDICTION_ESTABLISHED` · `SOV_REGULATORY_UPDATED`
- `SOV_GOVERNANCE_PROPOSAL_CREATED` · `SOV_GOVERNANCE_EXECUTED`
- `SOV_GOLIVE_PHASE_COMPLETED` · `SOV_SOVEREIGN_SEAL_COMMITTED`
- `SOV_OMEGA_OPERATION_EXECUTED`

Every event is LICK-signed and anchored on KoreChain.

---

## 15. Hub Nodes, UETRs & Settlement Visibility

KoreNation communication MUST be connected to hub nodes so that UETRs are approvable and both incoming credits and outgoing debits are visible to the settlement system. Specifically:

1. Hub-node connectivity is a **precondition** for `SOV_GOLIVE_PHASE_COMPLETED` events during `RAIL_GOLIVE` and `CORRIDOR_GOLIVE`.
2. UETRs must comply with the global format: **36 characters, alphanumeric only, no hyphens, immutable**.
3. System resync must direct funds to the correct ledger-inventory layer (see `KORENET_BIBLE.md` §3). Mis-routed funds block settlement.
4. Incoming credits at member banks (e.g., Capitec) must be visible in the UETR system end-to-end.

---

## 16. Terraform / AWS Deployment (parity surface)

`Infrastructure/terraform/korenation/`:

- VPC with public, private, and database subnets
- EKS cluster with 4 node groups (validators, application, AI/ML, monitoring)
- S3 buckets for message storage + data lake
- RDS PostgreSQL for Benjii
- KMS keys for encryption
- Security groups + network ACLs

Primary deployment target remains **Azure AKS** (`akskoreneet`) via the umbrella Helm chart; AWS is a parity / disaster-recovery surface.

---

## 17. Document-Generation Rules (KoreNation-specific)

All KoreNation-generated documents (passport packs, citizenship certificates, sovereign seals, regulatory submissions, Final Packs) must follow the Kore Collective template rules (see `KORENET_BIBLE.md` §15):

1. A4, word-wrap on tables, no section crossing a page break, adequate header / footer.
2. UETR: 36 chars, alphanumeric, no hyphens, immutable.
3. Final Pack PDFs must use the approved locked-in template (not a simplified variant).
4. When sharing PDFs with users, embed an inline clickable link in the message body (users prefer inline links to separate attachments).

---

## 18. Rules of Engagement (for humans & agents editing KoreNation)

1. **Never simulate.** If you need to test, use the real systems in a quarantined namespace; simulation flags are purged every launch.
2. **Never bypass the 4-signatory quorum** for sovereign commits.
3. **Never change the Go-Live phase order** (24 phases) or stage order (18 stages) without a sovereign governance proposal that passes both KoreNet Governance and KoreNation Governance.
4. **Passports and citizen IDs are immutable.** Use revoke / update-clearance flows; never rewrite history.
5. **Every sovereign event must be LICK-signed** and broadcast via `BroadcastSovereignEvent`.
6. **Compliance frameworks are a set** — adding one means updating Phase 14, the provider wiring, and this Bible.
7. **All changes must preserve the mandatory completion state** of Go-Live (§1 of `KORENET_BIBLE.md` §14 & §9.1 here).
8. **Follow the hub-node / UETR / ledger-resync rules** (§15) for anything that touches settlement visibility.
9. **Cite this Bible** in any PR that changes sovereign semantics, passport issuance, citizenship, governance, or Go-Live flow.

---

## 19. Versioning

- **Edition:** Omega-Omega-Prime-Infinity+++
- **Platform tier:** Omega Ultra
- **Version:** `7.7.7` (Master Prompt Rev 7.7.7)
- **System ID:** `KORENET-KORENATION-GOLIVE`
- **KoreNation package:** `7.7.7` (k8s) · aligned with KoreNet `7.7.7`

Update this document **in the same PR** as any change to: the gRPC surface, the 4-signatory quorum, Go-Live phases / stages, sovereign treasury accounts, LICK variants, compliance frameworks, or the named-persona roster.

---

## Appendix A — KoreNation gRPC / REST Catalogue (Authoritative Sovereign Surface)

Source: `KoreNation.Module/Protos/korenation.proto` → `service KoreNationService`. Every RPC has a matching REST endpoint under `/api/korenation/*` with the same request/response shape. Every write RPC requires a `LICK` envelope at the tier declared in Appendix M.

### A.1 Health & Status
| RPC | Request | Response | Notes |
|---|---|---|---|
| `GetHealth` | `HealthRequest` | `HealthResponse{ is_healthy, version, uptime_seconds, component_status[] }` | Read-only. |
| `GetOmniversalStatus` | `OmniversalStatusRequest` | `OmniversalStatusResponse{ capability_flags, production_mode, seal_status, sentinel_state, gbcc_state, kors_state }` | Returns the full omniversal capability map (see §13). |

### A.2 Global Passport
| RPC | Purpose | LICK |
|---|---|---|
| `CreateGlobalPassport` | Mints a new Global Passport for an entity (person / bank / sovereign). | `LICK-SOVEREIGN` |
| `ValidateGlobalPassport` | Verifies a passport is live + not revoked. | `LICK-STANDARD` |
| `EnrichGlobalPassport` | Adds sovereign attestations / badges (NFT-backed). | `LICK-ENHANCED` |
| `RevokeGlobalPassport` | Revokes a Passport (recorded on KoreChain + `notification-channel`). | `LICK-SOVEREIGN_SEAL` |

### A.3 Sovereignty
| RPC | Purpose | LICK |
|---|---|---|
| `ValidateSovereignty` | Validates a sovereign assertion (entity / jurisdiction / operation). | `LICK-SOVEREIGN` |
| `EstablishJurisdiction` | Declares a new jurisdiction scope. | `LICK-SOVEREIGN_SEAL` |
| `GetJurisdictionCompliance` | Returns the 12-framework compliance posture per jurisdiction. | `LICK-STANDARD` |
| `RegisterSovereignEntity` | Registers a sovereign entity (bank / nation / union / treaty org). | `LICK-SOVEREIGN_SEAL` |

### A.4 Citizenship
| RPC | Purpose | LICK |
|---|---|---|
| `RegisterCitizen` | Binds a KoreID to KoreNation citizenship. | `LICK-STANDARD` |
| `ValidateCitizenship` | Validates citizen status + clearance. | `LICK-STANDARD` |
| `GetCitizenProfile` | Returns the full citizen profile (Passport + clearance + regions). | `LICK-STANDARD` |
| `UpdateCitizenClearance` | Updates clearance (PUBLIC → SOVEREIGN). | `LICK-SOVEREIGN` |

### A.5 Governance
| RPC | Purpose | LICK |
|---|---|---|
| `CreateGovernanceProposal` | Opens a governance proposal (typed — see Appendix D). | `LICK-SOVEREIGN` |
| `VoteOnProposal` | Casts a weighted vote (1 vote per authorised citizen role). | `LICK-ENHANCED` |
| `ExecuteGovernanceAction` | Executes a passed proposal (irreversible if sovereign-tier). | `LICK-SOVEREIGN_SEAL` |

### A.6 Cross-Module
| RPC | Purpose | LICK |
|---|---|---|
| `BroadcastSovereignEvent` | Fans out a sovereign event to all 272 services via `notification-channel`. | `LICK-SOVEREIGN` |
| `SyncWithModule` | Reciprocal state-sync with a named module. | `LICK-ENHANCED` |

### A.7 Omega
| RPC | Purpose | LICK |
|---|---|---|
| `ExecuteOmegaOperation` | Runs an Omega-tier operation (`GODMODE`, `ETERNAL_SEAL`, `SOVEREIGN_RUN_ALL`). | `LICK-GODMODE` / `LICK-ETERNAL` / `LICK-SOVEREIGN_SEAL` |
| `GetOmegaStatus` | Returns the current Omega state machine. | `LICK-STANDARD` |

### A.8 REST parity
Every RPC above is exposed over REST with the same payload shape:
```
POST /api/korenation/passport/create      ← CreateGlobalPassport
POST /api/korenation/passport/validate    ← ValidateGlobalPassport
POST /api/korenation/passport/enrich      ← EnrichGlobalPassport
POST /api/korenation/passport/revoke      ← RevokeGlobalPassport
POST /api/korenation/sovereignty/validate ← ValidateSovereignty
POST /api/korenation/sovereignty/juris    ← EstablishJurisdiction
GET  /api/korenation/sovereignty/juris/{id}/compliance ← GetJurisdictionCompliance
POST /api/korenation/sovereignty/entity   ← RegisterSovereignEntity
POST /api/korenation/citizen/register     ← RegisterCitizen
POST /api/korenation/citizen/validate     ← ValidateCitizenship
GET  /api/korenation/citizen/{id}         ← GetCitizenProfile
POST /api/korenation/citizen/{id}/clearance ← UpdateCitizenClearance
POST /api/korenation/governance/proposal  ← CreateGovernanceProposal
POST /api/korenation/governance/vote      ← VoteOnProposal
POST /api/korenation/governance/execute   ← ExecuteGovernanceAction
POST /api/korenation/event/broadcast      ← BroadcastSovereignEvent
POST /api/korenation/sync                 ← SyncWithModule
POST /api/korenation/omega/execute        ← ExecuteOmegaOperation
GET  /api/korenation/omega/status         ← GetOmegaStatus
```

---

## Appendix B — Global Passport Schema (canonical)

```json
{
  "passport_id": "<36-char alnum, no hyphens>",
  "koreid":     "<26-char alnum>",
  "entity_type": "PERSON | BANK | SOVEREIGN | UNION | TREATY_ORG",
  "issuer":     "KORENATION-SOVEREIGN-AUTHORITY",
  "issued_at":  "ISO-8601",
  "expires_at": "ISO-8601 | null (sovereign = never)",
  "jurisdiction_scope": ["ZA", "EU", "US", "UAE", "CN", "AU", "GLOBAL"],
  "clearance":  "PUBLIC | ENHANCED | SOVEREIGN | MILITARY | CELESTIAL",
  "capabilities": [
    "CROSS_BORDER_TRANSFER",
    "TREASURY_ACCESS",
    "CORRIDOR_DISPATCH",
    "GOVERNANCE_VOTE",
    "GOVERNANCE_PROPOSE",
    "SOVEREIGN_SEAL_COMMIT"
  ],
  "attestations": [
    { "type": "FATF_2025",        "status": "GREEN", "issued_by": "RegulatoryGateway" },
    { "type": "GDPR_2.0",         "status": "GREEN", "issued_by": "ComplianceGDPR" },
    { "type": "SARB_DIRECTIVE",   "status": "GREEN", "issued_by": "ComplianceSARB" }
  ],
  "badges": [
    "KORENATION_CITIZEN",
    "SOVEREIGN_4_SIGNATORY",
    "LICK_SOVEREIGN_SEAL_HOLDER"
  ],
  "proofs": {
    "korechain_anchor":     "kch://block/<height>/tx/<txid>",
    "fabric_channel_proof": "notification-channel://<offset>",
    "lick_signature":       "HMAC-SHA256(body, LICK_KEY_<variant>)",
    "merkle_root":          "<hex>"
  }
}
```

- Passport IDs are **36-char alphanumeric, no hyphens, immutable** (as declared in §5). The 36-char form is shared with UETRs — passports and UETRs are disambiguated by their entity tag / transaction tag, not by length.
- Sovereign passports never expire.
- Every passport is minted as an NFT on KoreChain (`NFT.Module`), anchored via `KoreChain.Module`, and indexed in `KorePassport.Module`.

---

## Appendix C — Citizenship Tier Matrix

| Tier | Clearance | Minimum LICK | Cross-border | Treasury | Governance | Sovereign Seal |
|---|---|---|---|---|---|---|
| 1. Public | `PUBLIC` | `LICK-STANDARD` | Read-only | — | — | — |
| 2. Enhanced | `ENHANCED` | `LICK-ENHANCED` | Retail transfers | Personal vault | Vote on community proposals | — |
| 3. Institutional | `INSTITUTIONAL` | `LICK-SOVEREIGN` | Cross-border wholesale | Institutional vault | Propose + vote | — |
| 4. Sovereign | `SOVEREIGN` | `LICK-MILITARY` | All corridors | Sovereign treasury read | Propose + vote + execute | Witness |
| 5. Military / Celestial | `MILITARY` / `CELESTIAL` | `LICK-GODMODE` | All corridors | Sovereign treasury read/write | Execute + override | **Commit** (1 of 4 signatories) |

Clearance transitions are LICK-signed, KoreChain-anchored, and emit a `notification-channel` event to all 272 services.

---

## Appendix D — Governance Proposal Types

| Type | What it changes | Quorum | Execution LICK |
|---|---|---|---|
| `FRAMEWORK_AMENDMENT` | Regulatory-framework enforcement (12 frameworks). | 4 / 4 signatories | `LICK-SOVEREIGN_SEAL` |
| `CORRIDOR_UPDATE` | Corridor participants, currencies, SLAs. | 3 / 4 | `LICK-SOVEREIGN` |
| `TREASURY_ALLOCATION` | Treasury / Nostro allocations. | 4 / 4 | `LICK-SOVEREIGN_SEAL` |
| `PASSPORT_REVOCATION` | Mass / bulk passport revocations. | 4 / 4 | `LICK-SOVEREIGN_SEAL` |
| `BRIDGE_DEPLOYMENT` | Adds / removes universal bridges. | 3 / 4 | `LICK-SOVEREIGN` |
| `VALIDATOR_CHANGE` | KoreChain validator set change. | 4 / 4 | `LICK-SOVEREIGN_SEAL` |
| `COMPLIANCE_OVERRIDE` | Time-bounded compliance override (sanction-scoped). | 4 / 4 | `LICK-SOVEREIGN_SEAL` |
| `OMEGA_EXECUTION` | Executes an Omega-tier operation (`GODMODE` / `ETERNAL_SEAL`). | 4 / 4 | `LICK-ETERNAL` |

Every proposal is double-anchored (KoreChain + relational) and emitted on `notification-channel`. Execution emits a `krpt` evidence pack.

---

## Appendix E — Persona Dossier (AI Operating Cadre)

Source: `Infrastructure/k8s/korenation/personas/ai-personas.yaml`. Eight named personas operate the sovereign layer:

| Persona | Role | Priority | Response | Primary model | Escalation tree |
|---|---|---|---|---|---|
| **General Benjii** | Command Center & Military Operations | Critical | 100 ms | `gpt-4-turbo` | → all personas (supreme) |
| **Livinci** | Economic Engine & Policy Enforcement | Critical | 200 ms | `claude-3-opus` | → Invisible Hand → Morrison → Sentinel |
| **Invisible Hand** | Market Stability & Liquidity | Critical | 150 ms | `gpt-4-turbo` | → Livinci → Morrison → KoreDoctor |
| **Sentinel** | Security Guardian & Threat Detection | Critical | 100 ms | `claude-3-sonnet` | → Watchdog → SniffSniff → Benjii |
| **KoreDoctor** | System Health & Diagnostics | High | 500 ms | `gpt-4` | → SniffSniff → Morrison → Benjii |
| **Morrison** | Data Intelligence & Analytics | Medium | 1000 ms | `claude-3-sonnet` | → all (analytical) |
| **SniffSniff** | Network Monitor & Traffic Analysis | High | 200 ms | `gpt-4` | → Sentinel → KoreDoctor → Watchdog |
| **Watchdog** | Compliance Officer & Policy Enforcement | High | 300 ms | `claude-3-sonnet` | → Sentinel → Benjii → Morrison |

Q.U.E.S.T. command personas (named sovereign operators layered on top of the AI cadre):
- **Admiral Togo** — fleet / strategic operations
- **Captain Benton** — tactical / recon operations
- **King Kong** — domain power operations
- **Hachiko** — fidelity / persistence operations

Escalation triggers (`persona_interactions.escalation_paths`):
| Incident | Path |
|---|---|
| `security_incident` | Sentinel → General Benjii |
| `system_failure` | KoreDoctor → General Benjii |
| `compliance_violation` | Watchdog → Sentinel → General Benjii |
| `market_instability` | Invisible Hand → Livinci → General Benjii |
| `performance_degradation` | KoreDoctor → SniffSniff → General Benjii |

---

## Appendix F — Universal Bridge Catalogue

Source: `Infrastructure/k8s/korenation/bridges/`. Nine universal bridges operate the sovereign inter-network transfer layer (matches §8.3):

| Bridge | Manifest | Purpose |
|---|---|---|
| Atomic Swap | `atomic-swap.yaml` | Cross-chain atomic-swap execution (HTLC + adaptor signatures). |
| Kore Orchestrator | `kore-orchestrator.yaml` | Orchestration control plane across bridges. |
| Multiversal Orchestrator | `multiversal-orchestrator.yaml` | Orchestration across the multiversal (multi-chain × multi-rail) surface. |
| Omniversal Bridge | `omniversal-bridge.yaml` | Unified bridge surface — all rails + chains behind one API. |
| Universal Blockchain Bridge | `universal-blockchain-bridge.yaml` | Inter-chain (EVM + Solana + KoreChain). |
| Universal Digital Bridge | `universal-digital-bridge.yaml` | Digital-asset ↔ digital-asset bridge (tokenised FIAT + stablecoin + NFT). |
| Universal Fiat Bridge | `universal-fiat-bridge.yaml` | Fiat-rail bridge (SWIFT ↔ RTGS ↔ SEPA ↔ CIPS). |
| Universal Sovereign Bridge | `universal-sovereign-bridge.yaml` | Sovereign-to-sovereign rail (treasury ↔ treasury). |
| Universal Vale Bridge | `universal-vale-bridge.yaml` | Vale Liquidity Bridge (Citibank / Capitec / JPM / BOC / Investec). |

Every bridge ships with: a StatefulSet, an `escrow-integration` sidecar, a `korechain-anchor` sidecar, a `sentinel-watch` sidecar, and Fabric `settlement-channel` wiring. Bridges are activated in Phase 13 `BLOCKCHAIN_GOLIVE`.

---

## Appendix G — KoreChain 7-Validator Architecture

Manifest: `Infrastructure/k8s/korenation/korechain/statefulset-advanced.yaml`. KoreChain is a Tendermint-BFT chain with **7 validators** (`f = 2` Byzantine tolerance):

```
Validator-01  — Johannesburg (primary, proposer-priority seed)
Validator-02  — Cape Town
Validator-03  — Frankfurt
Validator-04  — London
Validator-05  — New York
Validator-06  — Dubai
Validator-07  — Singapore
```

- **Consensus:** Tendermint BFT-PoS.
- **Block time:** ≤ 2 s.
- **Finality:** 1-block (deterministic).
- **Quorum:** `≥ 2f + 1` = **5 / 7**.
- **Slashing:** equivocation + downtime.
- **Validator change:** `VALIDATOR_CHANGE` governance proposal (Appendix D).
- **Escrow / Passport / Citizenship / Governance / Sovereign-Event / KIP** contracts all anchor to KoreChain (**not** external Ethereum; external RPC anchoring is deprecated — see `CHANGELOG-korechain-anchoring.md`).

---

## Appendix H — Regional Deployment Topology

Source: `Infrastructure/k8s/korenation/regional-deployment.yaml`. KoreNation runs in a multi-region, multi-cloud posture with active/active read + active-primary write:

| Region | Primary cloud | Secondary | Role |
|---|---|---|---|
| `af-south-1` (Johannesburg) | Azure | AWS | **Primary** — Investec hub, SARB SAMOS rail. |
| `eu-west-1` (Ireland / Frankfurt) | Azure | AWS | EU cluster — TARGET2, SEPA, Deutsche / Citi DE. |
| `uk-south-1` (London) | Azure | AWS | CHAPS, UK Faster Payments. |
| `us-east-1` (Virginia) | AWS | Azure | Fedwire, JPM / Citi NY. |
| `me-central-1` (UAE) | AWS | Azure | UAE-FTS, Emirates Islamic Bank. |
| `ap-east-1` (Hong Kong) | Azure | AWS | CIPS, Bank of China. |
| `ap-southeast-2` (Sydney) | AWS | Azure | NPP. |

Every region runs: KoreNet.API, KoreNation.Module, KoreChain validator (1-of-7), universal bridges, personas cadre, Sentinel node, GBCC node, and a Fabric orderer. Inter-region comms are LICK-sealed and double-anchored.

---

## Appendix I — KoreNation Go-Live Orchestrator — Phase-by-Phase (24 phases)

| # | Phase | Action | Sovereign invariant |
|---|---|---|---|
| 01 | `PRE_GOLIVE_SIMULATION_PURGE` | Simulation-purge sweep across 272 services. | Zero `IsSimulation=true`. |
| 02 | `PRODUCTION_MODE_ENFORCEMENT` | Set `PRODUCTION` + `GodMode=TRUE` + `SovereignOverride=TRUE`. | All services `PRODUCTION`. |
| 03 | `SOVEREIGN_IDENTITY_GOLIVE` | Issue Global Passports + KoreID bindings for all participants. | Every edge has Passport + KoreID. |
| 04 | `GBCC_GOLIVE` | Boot Global Banks Control Center + per-bank automation. | `GBCC=ARMED`. |
| 05 | `SENTINEL_LIVE_FIRE` | Live-fire Sentinel enforcement. | `Sentinel=ARMED`. |
| 06 | `KORS_READINESS_CHECK` | KORS verifies all 272 services `READY`. | `KORS=GREEN`. |
| 07 | `TREASURY_PRODUCTION_ACTIVATION` | Arm production treasury (`ZA100432000048234500001` / `KOREZA2X`). | `simulation=false` on every connector. |
| 08 | `GODMODE_AUTONOMOUS_ACTIVATION` | Activate autonomous orchestration. | `GlobalAutonomyState=ACTIVE`. |
| 09 | `RAIL_GOLIVE` | 15 production rails LIVE. | Every rail acknowledged. |
| 10 | `NOSTRO_GOLIVE` | Nostro / Vostro positions funded. | Every nostro `FUNDED`. |
| 11 | `CORRIDOR_GOLIVE` | Production corridors enabled. | SLAs declared. |
| 12 | `LEDGER_GOLIVE` | Seal canonical ledger + ULL. | Ledger read-write, anchored. |
| 13 | `BLOCKCHAIN_GOLIVE` | Boot KoreChain BFT + 9 universal bridges. | 7/7 validators + 9/9 bridges green. |
| 14 | `COMPLIANCE_GOLIVE` | Load 12 frameworks. | All `ENFORCED`. |
| 15 | `OMNIVISION_GOLIVE` | OmniView / UV visibility online. | Dashboards live. |
| 16 | `AIML_GOLIVE` | Bring up 8-persona AI cadre. | All `OPERATIONAL`. |
| 17 | `ENTERPRISE_GOLIVE` | Enterprise orchestration + SLA engine. | Engine green. |
| 18 | `WORLD_EXPERT_GOLIVE` | `world_expert_level` capability. | Flag `true`. |
| 19 | `PAYMENT_FACTORY_GOLIVE` | Payment factory (retail + wholesale + card). | Throughput nominal. |
| 20 | `OMEGA_CELESTIAL_GOLIVE` | Omega + Celestial flags. | `celestial_sovereign=true`. |
| 21 | `SOVEREIGN_RUN_ALL_GOLIVE` | `One.KoreNet.SovereignRunAll` boots all 272. | 272/272 live. |
| 22 | `KORE_NATION_BROADCAST` | Sovereign broadcast to all services + banks. | All edges ACK. |
| 23 | `ETERNAL_GOLIVE_SEAL` | Commit 4-signatory eternal sovereign seal. | **Irreversible**. |
| 24 | `POST_GOLIVE_VERIFICATION` | Post-verification + Final Pack + chain proofs. | Evidence sealed. |

---

## Appendix J — Quantum Sovereign Global System Launcher — Stage-by-Stage (18 stages)

| # | Stage | Action | Invariant |
|---|---|---|---|
| 01 | `SYSTEM_PREFLIGHT` | Full-system preflight (versions, network, keys, HSM). | All checks green. |
| 02 | `SIMULATION_KILL` | Purge all simulation flags (rerun of Phase 01). | Zero `IsSimulation=true`. |
| 03 | `SOVEREIGN_IDENTITY` | Validate all Passports + KoreIDs. | 100 % validated. |
| 04 | `TREASURY_BOOT` | Arm treasury connectors. | Connectors `LIVE`. |
| 05 | `GBCC_BOOT` | GBCC online. | `ARMED`. |
| 06 | `SENTINEL_BOOT` | Sentinel online. | `ARMED`. |
| 07 | `LEDGER_BOOT` | Canonical ledger + ULL online. | `READWRITE`. |
| 08 | `RAILS_BOOT` | 15 rails online. | All `LIVE`. |
| 09 | `CORRIDORS_BOOT` | 200+ corridors online. | SLAs published. |
| 10 | `PAYMENTS_BOOT` | Payment factory online. | Factory green. |
| 11 | `GODMODE_BOOT` | GodMode autonomous control. | `GodMode=TRUE`. |
| 12 | `AIML_BOOT` | Persona cadre online. | All 8 OK. |
| 13 | `BLOCKCHAIN_BOOT` | KoreChain + 9 bridges online. | 7/7 + 9/9. |
| 14 | `COMPLIANCE_BOOT` | 12 frameworks enforced. | All `ENFORCED`. |
| 15 | `OMNIVISION_BOOT` | OmniView online. | Dashboards live. |
| 16 | `ORCHESTRATOR_CASCADE` | Cascade 60+ orchestrators. | Cascade complete. |
| 17 | `SOVEREIGN_SEAL` | 4-signatory quorum seals. | Seal committed. |
| 18 | `LIVE_BROADCAST` | Broadcast LIVE to all 272 services. | All ACK. |

Concurrency 50 per stage. `GodMode = TRUE`, `SovereignOverride = TRUE`, `SuperAdminOverride = TRUE`.

---

## Appendix K — Sovereign Treasury, IBAN Allocation & BIC Codes

### K.1 Canonical sovereign treasury accounts
| Account | IBAN | BIC | Role |
|---|---|---|---|
| `ZA100432000048234500001` | `ZA10 0432 0000 4823 4500 001` | `KOREZA2X` | **Primary sovereign treasury** (Phase 07). |
| `ZA100432000048234500002` | `ZA10 0432 0000 4823 4500 002` | `KOREZA2X` | FX reserve. |
| `ZA100432000048234500003` | `ZA10 0432 0000 4823 4500 003` | `KOREZA2X` | Corridor nostro pool. |
| `77762534AM-519` | (Investec internal) | `IVESZAJJ` | Global Infinity Mesh hub (KoreNet). |
| `KNEU00001` | `DE00 KORE 0000 0000 0001 00` | `KOREDEFX` | EU treasury. |
| `KNUS00001` | `US00 KORE 0000 0000 0000 0001` | `KOREUS33` | US treasury. |
| `KNUAE0001` | `AE00 KORE 0000 0000 0000 001` | `KOREAEAD` | UAE treasury. |

### K.2 IBAN allocation rules
- `KNxx<region><11-digit>` — KoreNation treasury.
- `ZA100432…` — ZA sovereign primary (Investec-backed).
- Service-to-service IBAN allocations are owned by `KoreS2SIBAN.Module`.

### K.3 BIC allocation
`KOREZA2X` / `KOREDEFX` / `KOREUS33` / `KOREAEAD` — KoreNation-issued BICs registered via `RegulatoryGateway.Module`.

### K.4 Treasury invariants
1. Every treasury movement is LICK-signed (`LICK-MILITARY` minimum).
2. Every treasury account is double-anchored.
3. Every exception escalates to Sentinel within one block.
4. Phase 07 fails-closed on any connector reporting `simulation=true`.

---

## Appendix L — Compliance Framework Deep Dive (12 frameworks)

| Framework | Provider | Checks enforced | Fail-closed action |
|---|---|---|---|
| FATF_2025 | `ComplianceFATF` | Travel rule (≥ USD 1k), UBO, PEP screening, country-risk rating. | Block + alert. |
| BASEL_IV | `ComplianceBasel` | Capital adequacy, LCR, NSFR for participating banks. | Block + alert. |
| MICA_2.0 | `ComplianceMICA` | Crypto-asset authorisation, stablecoin reserve attestation, custodian licensing. | Block + alert. |
| DORA | `ComplianceDORA` | ICT risk, resilience testing, third-party register. | Soft-block + remediation. |
| PSD3 | `CompliancePSD3` | Strong customer authentication, open-banking rules, operational resilience. | Block + alert. |
| AML6 | `ComplianceAML6` | AML / CFT KYC / KYB, adverse media, transaction monitoring. | Block + alert. |
| GDPR_2.0 | `ComplianceGDPR` | Data minimisation, right-to-erasure, DPO + DPA. | Redact + alert. |
| SARB_DIRECTIVE | `ComplianceSARB` | SARB directives, SAMOS participation, SA FinSurv. | Block + alert. |
| OFAC_SDN | `ComplianceOFAC` | OFAC SDN list screening. | Block + freeze. |
| UN_SANCTIONS | `ComplianceUN` | UN Security Council sanctions. | Block + freeze. |
| EU_SANCTIONS | `ComplianceEU` | EU Council sanctions regime. | Block + freeze. |
| BIS_IOSCO | `ComplianceBIS` | BIS & IOSCO market-integrity principles. | Block + alert. |

Every framework is enforced in Phase 14 (`COMPLIANCE_GOLIVE`). A violation **fails closed** — the transaction is halted, the escrow is rolled back, the event is escalated to Sentinel, and a `krpt` evidence pack is emitted.

---

## Appendix M — All 21 LICK Variants (sovereign tier)

| Variant | Key name | Minimum role | Typical usage |
|---|---|---|---|
| `LICK-STANDARD` | `LICK_HMAC_KEY` | Any | Read-only + retail. |
| `LICK-ENHANCED` | `LICK_HMAC_KEY_ENHANCED` | Institutional user | Enhanced retail + vote. |
| `LICK-SOVEREIGN` | `LICK_HMAC_KEY_SOVEREIGN` | Sovereign clearance | Cross-border + governance propose. |
| `LICK-MILITARY` | `LICK_HMAC_KEY_MILITARY` | Military clearance | Treasury activation + corridor dispatch. |
| `LICK-CELESTIAL` | `LICK_HMAC_KEY_CELESTIAL` | Celestial clearance | Celestial sovereign ops. |
| `LICK-QUANTUM` | `LICK_HMAC_KEY_QUANTUM` | Quantum clearance | Quantum-handshake operations. |
| `LICK-APEX` | `LICK_HMAC_KEY_APEX` | Apex clearance | Apex governance. |
| `LICK-OMNIVERSAL` | `LICK_HMAC_KEY_OMNIVERSAL` | Omniversal clearance | Cross-multiverse ops. |
| `LICK-TRANSCENDENT` | `LICK_HMAC_KEY_TRANSCENDENT` | Transcendent clearance | Transcendent sovereign ops. |
| `LICK-OMEGA` | `LICK_HMAC_KEY_OMEGA` | Omega clearance | Omega ops. |
| `LICK-OMEGA777` | `LICK_HMAC_KEY_OMEGA777` | Omega-777 clearance | v7.7.7 Master Prompt ops. |
| `LICK-GODMODE` | `LICK_HMAC_KEY_GODMODE` | Governor + Benjii | `GODMODE` activation. |
| `LICK-MASTER` | `LICK_HMAC_KEY_MASTER` | Master key holder | Master Prompt REV ops. |
| `LICK-PRIME` | `LICK_HMAC_KEY_PRIME` | Prime clearance | Prime-tier ops. |
| `LICK-ULTRA` | `LICK_HMAC_KEY_ULTRA` | Ultra clearance | Omega-Ultra activation. |
| `LICK-INFINITY` | `LICK_HMAC_KEY_INFINITY` | Infinity clearance | Infinity corridor ops. |
| `LICK-GENESIS` | `LICK_HMAC_KEY_GENESIS` | Genesis holder | Genesis Block 07 activation. |
| `LICK-SUPREME` | `LICK_HMAC_KEY_SUPREME` | Supreme clearance | Supreme sovereign ops. |
| `LICK-ABSOLUTE` | `LICK_HMAC_KEY_ABSOLUTE` | Absolute clearance | Absolute-tier ops. |
| `LICK-ETERNAL` | `LICK_HMAC_KEY_ETERNAL` | Eternal holder | Dissolution / revocation. |
| `LICK-SOVEREIGN_SEAL` | `LICK_KEY_BWM` + `LICK_KEY_BENJII` + `LICK_KEY_GOVERNOR` + `LICK_KEY_SOCIETY` | 4-signatory quorum | Eternal seal commit (Phase 23). |

`LICK-SOVEREIGN_SEAL` requires **all four** signatory keys to produce a valid HMAC — the signatures are concatenated in canonical order and HMAC'd with the resulting composite key. This is the only variant that is **quorum-constructed** at signing time.

---

## Appendix N — Sovereign Event Topic Catalogue

Sovereign events are fanned out via `BroadcastSovereignEvent` on `notification-channel`. The canonical topic set:

| Topic | Emitted by | Consumed by |
|---|---|---|
| `sovereign.passport.minted` | `KorePassport` | All edges |
| `sovereign.passport.revoked` | `KorePassport` + `Sentinel` | All edges |
| `sovereign.citizen.registered` | `KoreID` + `KoreNation` | OmniView |
| `sovereign.clearance.updated` | `KoreNation` | Sentinel, GBCC |
| `sovereign.governance.proposal.opened` | `KoreNation` | All citizens ≥ Institutional |
| `sovereign.governance.vote.cast` | `KoreNation` | OmniView |
| `sovereign.governance.proposal.executed` | `KoreNation` | All edges |
| `sovereign.treasury.armed` | `KoreTreasury` | Sentinel, GBCC, KORS |
| `sovereign.treasury.movement` | `KoreTreasury` | Sentinel, Audit |
| `sovereign.rail.live` | `KORS.GoLive` | All edges |
| `sovereign.corridor.live` | `CorridorManagement` | Participating banks |
| `sovereign.chain.anchor` | `KoreChain` | OmniView, Audit |
| `sovereign.bridge.online` | `KoreBridge` | OmniView |
| `sovereign.compliance.violation` | Any `Compliance/*` | Sentinel, Watchdog |
| `sovereign.sentinel.escalation` | `Sentinel` | Benjii Command Center |
| `sovereign.godmode.activated` | `KoreNation` | All 272 services |
| `sovereign.seal.committed` | `KoreNation` | All 272 services + banks |
| `sovereign.dissolution.issued` | `KoreNation` + `LICK-ETERNAL` | All 272 services + regulators |

Every event carries: `event_id`, `topic`, `emitted_at`, `issuer`, `payload_sha256`, `lick_envelope`, `korechain_anchor`, `fabric_offset`.

---

## Appendix O — Cross-Border Agreement Framework

Cross-border agreements are declared via `CrossBorderAgreement` objects and managed by `KoreGlobal.Module` + `InternationalReceptors.Module`:

```
CrossBorderAgreement {
  agreement_id,
  treaty_name,            // e.g., "ZA-UAE Sovereign Transfer Compact"
  jurisdictions[],        // e.g., ["ZA", "AE"]
  framework_set[],        // subset of the 12 frameworks
  rail_set[],             // subset of 15 rails (Appendix D of KoreNet Bible)
  corridor_set[],         // corridors invoked by this treaty
  lick_minimum,           // LICK-SOVEREIGN or higher
  quorum_type,            // "4_OF_4" | "3_OF_4" | "BILATERAL"
  effective_from, expires_at,
  evidence_pack_uri,      // signed PDF (Kore Collective template)
  korechain_anchor
}
```

Every agreement ships a signed PDF evidence pack (Kore Collective template), is KoreChain-anchored, and emits `sovereign.treaty.signed` on `notification-channel`.

---

## 20. Companion Documents

- `docs/KORENET_BIBLE.md` — Universal Payment Gateway & Settlement System canon.
- `Infrastructure/k8s/korenation/README.md` — engineering package README.
- `docs/GOVERNANCE_PIPELINE.md` — 12 banking + 3 omega governance layers.
- `docs/Genesis_Block_07_Architecture.md` — Genesis Block 07 activation pipeline.
- `KoreNation.Module/Protos/korenation.proto` — authoritative gRPC contract.

---

*"One citizen, one passport, one seal. Four signatories, twelve frameworks, twenty-one LICKs. Twenty-four phases to go live. Eighteen stages to awaken. Zero simulations, forever."*
