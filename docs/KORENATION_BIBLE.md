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

## 20. Companion Documents

- `docs/KORENET_BIBLE.md` — Universal Payment Gateway & Settlement System canon.
- `Infrastructure/k8s/korenation/README.md` — engineering package README.
- `docs/GlobalInfinityMesh.md` — hub topology & Vale liquidity bridge.
- `docs/GOVERNANCE_PIPELINE.md` — 12 banking + 3 omega governance layers.
- `docs/Genesis_Block_07_Architecture.md` — Genesis Block 07 activation pipeline.
- `docs/NOMFC_Investec_Primary_Node.md` — sovereign hub node spec.
- `KoreNation.Module/Protos/korenation.proto` — authoritative gRPC contract.

---

*"One citizen, one passport, one seal. Four signatories, twelve frameworks, twenty-one LICKs. Twenty-four phases to go live. Eighteen stages to awaken. Zero simulations, forever."*
