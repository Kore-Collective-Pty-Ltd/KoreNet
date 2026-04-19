# KoreNet Bible

**Canonical reference for KoreNet Omega Ultra v7.7.7 — Universal Payment Gateway & Settlement System.**

> This is the source-of-truth reference ("Bible") for the KoreNet platform. It explains **what** KoreNet is, **how** it is built, and **which rules every module, operator, and integrator must respect**. Where something here disagrees with a module-level README, the module README is the more specific document — but any drift must be reconciled back to this Bible.

---

## 1. Mandate & Doctrine

KoreNet is a **sovereign-grade financial orchestration platform** for high-value cross-border settlements, multi-rail banking connectivity, institutional vault management, and bridging traditional fiat banking with distributed ledger technology.

Immutable operating doctrine (applies to every module, script, pipeline, and deployment):

1. **No simulations in production.** Every production path executes against real rails, real banks, real ledgers, real HSMs. Simulation, mock, stub, and dry-run code paths are explicitly purged during Go-Live.
2. **Fail-closed.** Any validation, compliance, governance, or signature failure halts the flow. A transaction that cannot be proven safe is not executed.
3. **Evidence-driven.** Every material action produces a cryptographic, auditable artefact (LICK signature, UETR anchor, ledger row, MT message, PDF pack, chain proof).
4. **Policy-gated.** Every money-moving operation is evaluated by the Governance Pipeline (12 banking layers + 3 omega layers) before execution.
5. **Audit-anchored.** State is **double-anchored** — mirrored in the relational ledger and on the cryptographic chain (KoreChain).
6. **LICK-signed.** Production enforcement requires HMAC-SHA256 `LICK` signing; unsigned production calls are rejected.

---

## 2. Platform Topology

```
┌────────────────────────────────────────────────────────────────────────────┐
│                          External Clients / Banks                          │
│   (Capitec, Investec, Standard Bank, JPM, Citi, HSBC, ABSA, OVEX, …)       │
└───────────────┬──────────────────────────────────────────────┬─────────────┘
                │                                              │
        SWIFT / ISO 20022                                RTGS / SAMOS /
        (KoreBridge)                                     SEPA / Fedwire
                │                                              │
┌───────────────▼──────────────────────────────────────────────▼─────────────┐
│                              KoreNet.API                                   │
│     Gateway • Auth (JWT + LICK) • Transfer Orchestration • Swagger         │
└───────────────┬──────────────────────────────────────────────┬─────────────┘
                │                                              │
     ┌──────────▼───────────┐                    ┌─────────────▼─────────┐
     │   Governance         │                    │   Rail Dispatcher     │
     │   Pipeline           │                    │   (domestic + intl)   │
     │   (12B + 3Ω)         │                    └─────────────┬─────────┘
     └──────────┬───────────┘                                  │
                │                                              │
┌───────────────▼──────────────────────────────────────────────▼─────────────┐
│            Common.Fabric  —  Fabric-First Communication Layer              │
│   Hyperledger Fabric channels: microservice-comm / transaction-channel /   │
│   settlement-channel / compliance-channel / notification-channel / krpt    │
└───┬───────────┬───────────┬───────────┬───────────┬───────────┬────────────┘
    │           │           │           │           │           │
┌───▼───┐  ┌────▼───┐  ┌────▼────┐ ┌────▼────┐ ┌────▼────┐ ┌────▼────┐
│Sentinel│ │  GBCC  │  │  KORS   │ │ KoreVault│ │KoreChain│ │KoreBridge│
│(watch) │ │(banks) │  │(go-live)│ │ (liquid.)│ │ (anchor)│ │(ISO20022)│
└────────┘ └────────┘  └─────────┘ └──────────┘ └─────────┘ └──────────┘
```

KoreNet is composed of **158+ .NET 10 service modules** (`*.Module`), a Python `korenet_infrastructure` layer, and a Go/Helm/Kubernetes control plane. Everything sits behind a single `KoreNet.API` gateway and the `Common.Fabric` shared infrastructure library.

> **Note on the two counts.** The **158** figure refers to the `.NET` service-module assemblies (`*.Module/`) in the C# solution; the **272** figure used elsewhere (and in the KoreNation Bible) is the total count of deployed services across every technology — the 158 `.NET` modules plus the Python `korenet_infrastructure` services, the Go/Helm control-plane services, the `KoreNation.Module` sovereign stack, and the `Infrastructure/k8s/korenation/` engineering package (validators, bridges, AI services, command centre, gateway, personas). **KORS** treats all **272** as first-class and will block Go-Live until every one of them reports READY.

---

## 3. The 6-Layer Payment Processing Architecture

Every value-bearing transaction flows through six strictly ordered layers. Each layer is protected by a dedicated Escrow Smart Contract (ESC) and a Governance gate.

| # | Layer | Purpose | Escrow Contract |
|---|-------|---------|-----------------|
| 0 | Account Validation | 0-value test transaction confirms account exists and is active | `AccountValidationEscrow.sol` |
| 1 | Settlement Posting | Funds move to settlement / nostro account; bank clears | `SARBSettlementEscrow.sol` / `CrossBorderEscrow.sol` |
| 2 | Ledger Posting | Post to common ledger **only after** settlement cleared | `LedgerPostingEscrow.sol` |
| 3 | Merge & Reconcile | Reconcile ledger with account; balance must match settled funds | `ReconciliationEscrow.sol` |
| 4 | Payment Execution | Payment references ledger tx; core banking updates status | `PaymentExecutionEscrow.sol` |
| 5 | Product Integration | KoreVault / KoreCard / KoreNet pull from reconciled ledger | `ProductSyncEscrow.sol` |

`MasterEscrowController.sol` orchestrates all six layers per transaction. Every contract exposes the same surface: `lockFunds()`, `validateConditions()`, `executeLayer()`, `confirmCompletion()`, `initiateRollback()`. A failure at any layer triggers atomic rollback of all prior layers via the controller.

**Invariant:** Layer N+1 MUST NOT run until Layer N has emitted a `confirmCompletion` event recorded on KoreChain and signed by the Master Escrow Controller.

---

## 4. Governance Pipeline — 12 Banking Layers + 3 Omega Layers

All money-moving operations are mandatorily evaluated by `KoreNet.Governance` before execution. Bypass detection is enforced by `KoreNet.TransactionGate`.

### 4.1 The 12 Banking Layers
| # | Layer | Provider | Concern |
|---|-------|----------|---------|
| 1 | Liquidity | `ILiquidityProvider` | Available liquidity ≥ transaction amount |
| 2 | CapitalAdequacy | `IExposureProvider` | CAR ≥ 8% |
| 3 | CounterpartyExposure | `IExposureProvider` | Counterparty exposure within limits |
| 4 | CorridorEligibility | `ICorridorPolicyProvider` | Corridor eligible, not paused |
| 5 | ComplianceSanctions | `ISanctionsComplianceProvider` | Counterparty/corridor not sanctioned/prohibited |
| 6 | CreditLines | `IExposureProvider` | Credit-line utilisation within limits |
| 7 | SettlementRisk | `ISettlementRiskProvider` | Method supported, risk score acceptable |
| 8 | LiquidityCoverageRatio | `ILiquidityProvider` | LCR ≥ 1.0 |
| 9 | SystemicExposure | `IExposureProvider` | Systemic exposure within limits |
| 10 | ReserveIntegrity | `IReserveProvider` | Reserve backing intact, ratio ≥ 1.0 |
| 11 | TreasuryPolicy | `ITreasuryRulesProvider` | Within treasury policy & strategic capital |
| 12 | FinalSettlementIntegrity | `ILedgerIntegrityProvider`, `ISettlementRiskProvider` | Ledger coherent, no duplicates, settlement consistent |

### 4.2 The 3 Omega Layers
| # | Layer | Concern |
|---|-------|---------|
| 1 | Reflexive | Ledger coherence, duplicate detection, contradictory state, re-entrant execution |
| 2 | Teleological | Liquidity-band positioning, strategic capital use, corridor suitability |
| 3 | SovereignFoundational | Reserve backing integrity, sovereign constraints, survivability thresholds |

### 4.3 Verdicts
`Allow · AllowWithConditions · Hold · Reject · Escalate · KillSwitch`

Decision logic:
- **SovereignFoundational hard invariant failure** → `Reject` or `KillSwitch`.
- **Sanctions / prohibited corridor** → `Reject`.
- **Material capital inadequacy / reserve break** → `Hold` or `Reject`.
- **Conditional issues** → `AllowWithConditions` or `Escalate`.

`KoreNet.TransactionGate` re-evaluates the pipeline at the **Settlement Release Gate** immediately before any irreversible operation (ledger finalisation, external dispatch, vault movement).

---

## 5. Fabric-First Communication

All inter-module communication is **primary-path routed through Hyperledger Fabric channels**. APIs are external interfaces / fallback only.

Channels:
- `microservice-comm` — primary inter-service RPC
- `transaction-channel` — transaction processing
- `settlement-channel` — settlement processing
- `compliance-channel` — compliance & audit
- `notification-channel` — events & notifications
- `krpt-channel` — KRPT automation & triggers

Every service registers itself on startup via `fabric_channel_manager.invoke_microservice_function('service-registry', 'register_service', …)`. Every inter-service call is logged immutably in the Fabric ledger and constitutes part of the audit trail.

**Rule:** No service may call another service over HTTP/gRPC directly when a Fabric channel path is available. The only sanctioned fallback is when Fabric is demonstrably unavailable, and that fallback emits a `fabric_fallback_activated` event.

---

## 6. Canonical Concepts (Glossary of Truth)

| Term | Meaning |
|------|---------|
| **LICK** | HMAC-SHA256 signing envelope required on every production-enforcement call. `LICKSovereign.Module` issues sovereign-tier LICKs. |
| **LICK Extraction** | Process for withdrawing liquidity from a sovereign vault via signed instruction. |
| **UETR** | Unique End-to-End Transaction Reference. **36 characters, alphanumeric only, no hyphens**, immutable once generated. Anchored by `UetrAnchorService`. |
| **Sovereign Vault** | Institutional liquidity container (see `KoreVaults`). Holds high-value assets with multisig + PayLockX locking. |
| **PayLockX** | Threading-aware vault locking / escrow mechanism. Guarantees real-time balance consistency, multisig validation with threading, and cryptographic audit trails. |
| **Genesis Pipeline** | Multi-stage sequence for system activation and handover. `GenesisBlock07.Module` is the current generation. |
| **KIP** | KoreNet Integration Protocol — ledger resync and CBS reporting (`kip_cbs_visibility_sync`). |
| **RailDispatcher** | Routing engine selecting domestic vs international rails (SWIFT, RTGS, SEPA, Fedwire, CHAPS, CIPS, NPP, Blockchain). |
| **ULL** | Universal Liquidity Ledger. Quantum liquidity mirroring (`ULL.Module`, `LICK.Module`) with MASL/QCE aggregation and Gyro rebalancer. |
| **UV / OmniVision** | Multi-tier visibility layer for real-time ledger state (`OmniView.Module`, `UV Reconciler` worker). |
| **Drift Score** | Metric comparing five ledger layers for reconciliation integrity. |
| **APO Pipeline** | State machine `Visible → Spendable` for financial assets. |
| **NCD** | Negotiable Certificate of Deposit — institutional funding instrument (`NCD_Issuance_Orchestrator_Pack`). |
| **Hummingbird** | AI-driven behavioural monitoring / sniff-trace analysis (`Hummingbird.Module`). |
| **Fail-Closed** | Safety principle halting execution on any validation error. |
| **Double-Anchoring** | Mirroring database state on a cryptographic chain. |
| **GBCC** | Global Bank Command Centre — per-bank automation & profile activation. |
| **KORS** | KoreNet Operational Readiness System — confirms readiness of all 272 services before Go-Live. |
| **Sentinel** | Monitoring, risk enforcement, anomaly detection, self-healing, audit services. |
| **OmegaOmega / Omega Ultra** | The v7.7.7 platform tier: Military Sovereign × Omniversal × Universal × Passport × Symbolic × KoreOrchestrator. |

---

## 7. Module Map (the 158-Module Landscape)

Modules are grouped by responsibility. Not exhaustive — see `dotnet sln list` for the authoritative list.

### 7.1 Gateway, Orchestration & Core
`KoreNet.API` · `KoreNet.Data` · `KoreNet.Ledger.Core` · `KoreNet.Sovereign.Core` · `Common.Fabric` · `Fabric.Data` · `KoreOrchestrator.Module` · `KoreOrch.Module` · `Enterprise.Orchestration.Module` · `One.KoreNet.Module` · `Extensions.Module`

### 7.2 Rails & Messaging
`SwiftGateway.Module` · `KoreISO20022.Module` · `KoreBridge.Module` · `RTGSConnector.Module` · `Rails.Module` · `RailSync.Module` · `MessagingRail.Adapters.Module` · `AzureEventGrid.Integration.Module` · `SignalR.Integration.Module`

### 7.3 Settlement, Reconciliation & Finality
`AtomicSettlement.Module` · `AtomicSwap.Module` · `SettlementClearing.Module` · `PaymentFinality.Module` · `PaymentReconciliation.Module` · `PaymentDiagnostics.Module` · `KoreNet.SAPaymentVisibility.Module`

### 7.4 Vaults, Escrow & Liquidity
`KoreVault.CreditReconciliation` · `SovereignEscrow.Module` · `Escrow.Module` · `PayLocksX.Module` · `PayBlockX.Module` · `ExchangeLiquidity.Module` · `LiquidityCard.Module` · `MoneySupply.Module` · `Treasury.Module` · `NostroManagement.Module` · `ULL.Module` · `LICK.Module` · `LICKSovereign.Module`

### 7.5 Cards, Tokens & Accounts
`KoreCard.Module` · `KoreCardGateway.Module` · `KoreCardOrchestrator.Module` · `CardManagementPortal.Module` · `CardProcessor.Module` · `CardCorrespondence.Module` · `CardTokenVault.Module` · `KoreNet.AccountsOrchestrator.Module` · `UnifiedAccountView.Module` · `TokenLaunch.Module` · `Tokenization.Module` · `NFT.Module`

### 7.6 Chain, Bridges & DeFi
`KoreChain.Module` · `KoreChain.Orchestration.Module` · `ChainDeployment.Module` · `BridgeDeployment.Module` · `SmartContractDeployment.Module` · `SmartContracts.Module` · `KoreDex.Module` · `KoreExchange.Module` · `Binance.Module` · `Kraken.Module` · `OKX.Module` · `Stablecoin.Module` · `FlashLoan.Module` · `FlashMint.Module` · `BitcoinService.Module` · `BlockchainMonitor.Module` · `CryptoHostService.Module` · `AtomicSwap.Module`

### 7.7 Identity, Compliance & Regulatory
`KoreID.Module` · `KorePassport.Module` · `KoreAudit.Module` · `KoreGuard.Module` · `KoreNet.JPM.Genesis.Module` · `JPM.Module` · `JPMPrimevalSource.Module` · `RegulatoryGateway.Module` · `Validation.Module` · `Compliance/*`

### 7.8 Governance, Risk & Assurance
`Sentinel.Module` · `Sentinel.Core` · `Sentinel.Escalation.Module` · `Sentinel.Inbound.Module` · `Sentinel.Persona.Module` · `SentinelLiveMonitor.Module` · `SentinelWebApi` · `Sentinel.ForceClear` · `GBCC.Module` · `GBCC.PerBankAutomation.Module` · `GSSC.Module` · `KORS.GoLive.Module` · `KCSA.Module` · `KESF.Module` · `DeadManSwitch.Module` · `Watchdog.Module` · `MLG.AnomalyHunt.Module` · `Hummingbird.Module` · `SniffSniff.Module` · `Quest.Module`

### 7.9 Mesh, Observability & AI
`GlobalMesh.Module` · `KoreMesh.Module` · `SatelliteMesh.Module` · `ApiKoreMesh.Module` · `OmniView.Module` · `OmniView` · `Monitoring.Module` · `InspectorGadget.Module` · `KoreAI.Integration.Module` · `DevinAI.Integration.Module` · `AzureAIFoundry.Module` · `NvidiaAIFoundry.Integration.Module` · `MicrosoftFabric.Integration.Module`

### 7.10 Specialist / Sovereign
`KoreNation.Module` (see `KORENATION_BIBLE.md`) · `KoreGlobal.Module` · `GeneralBenjii.CommandCenter.Module` · `GeneralBenjii.Allocation.Module` · `InternationalReceptors.Module` · `CorridorManagement.Module` · `GenesisBlock07.Module` · `IFICH.Module` · `KMA.Module` · `UAL.Module` · `UCC.Module` · `UFG.Module` · `UMA.Module` · `USA.Module` · `Sahara.Module` · `Supersonic.Module` · `QuantumHandshake.Module`

---

## 8. Ledger Model — Double Anchoring

Every material state transition is persisted in **two** places:

1. **Relational Ledger** — PostgreSQL tables managed by `Fabric.Data` / `KoreLedger.Module`.
2. **Cryptographic Chain** — KoreChain (Tendermint BFT, 7 validators) + Hyperledger Fabric channel log.

The **Drift Score** compares five ledger layers: (a) relational, (b) Fabric channel log, (c) KoreChain anchor, (d) bank core-banking system, (e) KoreVault position. A non-zero drift triggers `KorePulse` re-poll and, if persistent, a Sentinel escalation.

### 8.1 APO State Machine
```
Visible  →  Available  →  Clearing  →  Cleared  →  Spendable
```
State transitions are gated by governance + escrow confirmations and are only valid when the originating UETR is anchored.

---

## 9. Rails, Corridors & the Global Infinity Mesh

KoreNet supports the following production rails:

- **SWIFT GPI / ISO 20022** (via `KoreBridge.Module` + `SwiftGateway.Module`)
- **TARGET2**
- **FEDWIRE**
- **CHAPS**
- **SARB RTGS / SAMOS** (SA domestic)
- **SEPA** (EU)
- **CIPS** (CN)
- **NPP** (AU)
- **Blockchain rails** (BTC / ETH / BSC / Solana / Polygon / Stablecoin corridors)

### 9.1 Global Infinity Mesh (hub-and-spoke)
- **Hub:** Investec Bank Limited (`IVESZAJJ`), Sovereign Account `77762534AM-519`, Infinity features enabled.
- **Vale Liquidity Bridge participants:** Citibank, Capitec, JP Morgan, Bank of China (payouts via BOC).
- **Supported currencies:** EUR, USD, ZAR, USDT, USDC, BTC, ETH, BNB, SOL.
- **Endpoint:** `vale.korenet.cloud`.
- **Brand / registered entity:** `#NotOnMyContinent (#NOMFC)` / The 4one7 Movement NPO.
- **Initialisation lifecycle:** `enabled → initialized → synced → goLive`.
- **Schemas:** see `scripts/initialize_global_mesh.py` for the example data and the GlobalMesh Dashboard for the rendering surface.

---

## 10. Ops Superstack

`ops.korenet.cloud` is the operator plane. It is composed of:

- **Ops Dashboard API** (ASP.NET Core 10)
- **Kore Orchestrator** (`orchestrator.korenet.cloud`) — workflow state machine
- **Workers:** Instruction Processor · UV Reconciler · Escalation Dispatcher
- **Azure Service Bus queues:** `korenet-instructions`, `korenet-uv-reconciliation`, `korenet-escalations` (+ DLQs)
- **Connector Governance:** Certification Gate · Scorecard Engine · SLA evaluator
- **Topology graph:** PostgreSQL-backed (`KoreNet.Topology`)

All operator actions are LICK-signed and emit Sentinel audit events.

---

## 11. Security Model

- **Dual-layer encryption:** AES-256 at rest + TLS 1.3 in transit.
- **M-of-N multisig** on every sovereign-tier operation. `V_auth = 1 if Σ(S_j * K_j) >= M else 0`.
- **JWT** for session auth; **LICK HMAC-SHA256** for production enforcement.
- **Rate limiting + DDoS** at the Envoy gateway.
- **Merkle tree** generation for every transaction batch.
- **Key custody:** Azure Key Vault (`koreconfigsa`) + HSM integration via Benjii control plane.
- **Zero Trust:** all inter-service traffic is authenticated; NetworkPolicy default-deny in Kubernetes.

### 11.1 Mathematical Invariants
- **Balance perpetuation:** `B_t = B_{t-1} + Σ(T_in - T_out) * V_auth`
- **Co-signer validation:** `V_auth = 1 if Σ(S_j * K_j) >= M else 0`
- **KorePulse polling:** `F_p = max(F_min, ln(T_24h + 1)/α)`
- **Stablecoin transition:** `α(t) = 0.5 * (1 - e^(-t/180))`

---

## 12. API Surface (stable)

Base URL: `https://api.korenet.cloud` (prod) · `http://localhost:8000` (local)
Swagger: `/api/docs` · Operator Dashboard: `/dashboard`

### 12.1 Vault
- `GET /api/vault/{vaultId}/balance`
- `POST /api/vault/{vaultId}/update`
- `POST /api/vault/paylockx`
- `POST /api/vault/{vaultId}/validate-multisig`

### 12.2 Transfer
- `POST /api/transfer/vault-to-vault`
- `POST /api/transfer/crypto-transfer`
- `POST /api/transfer/fiat-conversion`
- `POST /api/transfer/lick-extraction`
- `GET  /api/transfer/status/{transferId}`

### 12.3 Escrow
- `POST /api/escrow/initialize`
- `GET  /api/escrow/status/{transactionId}`
- `POST /api/escrow/progress/{transactionId}`
- `POST /api/escrow/rollback/{transactionId}`
- `GET  /api/escrow/contracts/{transactionId}`

### 12.4 Universal Payment Gateway
- `POST /api/gateway/process-payment`
- `GET  /api/gateway/layer-status/{transactionId}`
- `POST /api/gateway/reconcile`
- `GET  /api/gateway/audit-trail/{transactionId}`

### 12.5 Identity
- `POST /api/identity/create`
- `GET  /api/identity/{userId}`

All write endpoints require a valid JWT **and** a LICK envelope; missing either results in `401 LICK_REQUIRED`.

---

## 13. Build, Run & Release

### 13.1 Toolchain
- .NET 10.0.100 (`global.json`)
- Python 3.12 (venv at `.venv/`)
- Go 1.24.1 (for `koredoctor`, `SentinelCLI`, `supersonic-injector`)
- Helm 3 / kubectl / Azure CLI / `azmcp`
- Docker / Azure Container Registry (`korenetsacr.azurecr.io`)

### 13.2 Build
```bash
dotnet restore KoreNet.Solution.sln
dotnet build   KoreNet.Solution.sln -c Release
go build -o bin/koredoctor ./cmd/koredoctor
docker build -t korenet-api:latest -f deploy/korenet-api/Dockerfile .
```

### 13.3 Test
```bash
source .venv/bin/activate && pytest -q          # 759+ Python tests
go test ./...                                    # Go tests
dotnet test KoreNet.Solution.sln -c Release      # .NET tests
```

### 13.4 Lint
```bash
pre-commit run --all-files
black --check .
isort --check-only --profile black .
```

### 13.5 Run local API
```bash
source .venv/bin/activate && \
KORENET_JWT_SECRET=$KORENET_JWT_SECRET \
KORENET_ADMIN_PASSWORD=$KORENET_ADMIN_PASSWORD \
uvicorn korenet_infrastructure.api.app:app --host 0.0.0.0 --port 8000
```

### 13.6 Deploy to AKS (`akskoreneet`)
```bash
cd Infrastructure/helm
./build-images.sh     # parallel container builds
./deploy-umbrella.sh  # helm install korenet ./korenet-umbrella
```

---

## 14. Go-Live Doctrine

The KoreNation Go-Live Orchestrator is the **supreme production activation engine** (`Common.Fabric/Services/KoreNationGoLiveOrchestrator.cs`). It executes **24 phases** with full autonomy:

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

**Mandatory completion state** for every Go-Live execution:
- `Sentinel` = **ACTIVE / ARMED**
- `GBCC` = **ACTIVE / ARMED**
- `KORS` = **ACTIVE / ARMED**
- `GlobalAutonomyState` = **ACTIVE**
- All 272 services = **production-mode**, **zero simulations**.

Concurrency per phase: 50. `GodMode = TRUE`, `SovereignOverride = TRUE`. Phase 23 is **eternal & irreversible**.

---

## 15. Documentation Format Rules (mandatory when KoreNet generates docs)

These rules apply to every PDF, payment slip, remittance slip, deposit slip, metadata pack, Final Pack, and official document produced by KoreNet tooling.

1. **Page size:** A4.
2. **Word-wrap** enabled on all tables (no text overflow).
3. **No section crosses a page break** — use page-break logic to keep sections together.
4. **Adequate header / footer space** — use the Kore Collective template.
5. **UETR format:** exactly 36 characters, alphanumeric only, **no hyphens**, immutable after generation.
6. **Final Pack PDFs** must use the approved locked-in template (not a simplified table-based variant). If template is unclear, confirm before generating.
7. **Do not embed secrets** in plaintext in any generated doc.

---

## 16. Repository Layout (top-level)

```
KoreNet/
├── KoreNet.API/                    # Gateway & HTTP surface
├── KoreNet.Data/                   # Data access
├── KoreNet.Ledger.Core/            # Core ledger primitives
├── KoreNet.Sovereign.Core/         # Sovereign-tier primitives
├── Common.Fabric/                  # Fabric-first comms, audit, security, services
├── Fabric.Data/                    # gRPC persistence layer + DbContext
├── *.Module/                       # 158+ service modules
├── KoreEcoSystem/repos/*/          # Per-repo docs (ARCHITECTURE.md, RUNBOOKS.md)
├── Infrastructure/
│   ├── helm/korenet-umbrella/      # Umbrella Helm chart
│   ├── k8s/korenation/             # KoreNation k8s manifests
│   ├── terraform/                  # Terraform modules (Azure + AWS)
│   ├── koredoctor/                 # Go health-check CLI
│   └── monitoring/                 # Prometheus / Grafana
├── scripts/                        # Python tooling & reports
├── korenet_infrastructure/         # Python rail connectors & services
├── docs/                           # Architecture, runbooks, governance, this Bible
├── tests/                          # Python test suite (759+)
└── .agents/skills/                 # Devin skill definitions
```

---

## 17. Rules of Engagement (for humans & agents editing KoreNet)

1. Respect the doctrine (§1). No simulations, no mocks, no placeholders in production paths.
2. Never bypass the Governance Pipeline. Adding a new money-moving endpoint requires wiring through `KoreNet.TransactionGate`.
3. Never introduce direct DB writes that bypass `Fabric.Data` / `KoreLedger.Module`.
4. Every new UETR must be generated via the `UetrAnchorService`. Never format it with hyphens.
5. Every production-enforcement call must be LICK-signed.
6. Every new bank / rail / corridor must be registered in `GlobalMesh` + `CorridorManagement.Module` + `config/banks/`.
7. Hub-node connectivity is required for UETR approval visibility. Resync must route funds to the correct ledger-inventory layer.
8. CI must pass (lint + typecheck + tests). Do not skip hooks. Do not `--amend`.
9. Follow the Kore Collective template for every generated financial document (§15).
10. When in doubt, cite this Bible in the PR description.

---

## 18. Versioning

- **Platform tier:** Omega Ultra
- **Version:** `7.7.7`
- **KoreNation package:** `7.7.7`
- **Kubernetes:** ≥ 1.28
- **Helm:** 3.x
- **Terraform:** ≥ 1.5

This Bible is versioned alongside the platform. Update this document **in the same PR** as any change that alters doctrine, the 6-layer architecture, the governance pipeline, the glossary, or the Go-Live doctrine.

---

## 19. Companion Documents

- `docs/KORENATION_BIBLE.md` — sovereign nation, governance & citizenship canon.
- `docs/GOVERNANCE_PIPELINE.md` — 12B + 3Ω evaluator reference.
- `docs/ULL.md` — Universal Liquidity Ledger settings & operators.
- `docs/SentinelOpsPlaybook.md` — Sentinel operator procedures.
- `docs/SentinelOpsQuickRef.md` — Sentinel quick reference.
- `docs/Genesis_Block_07_Architecture.md` — Genesis Block 07 activation pipeline.

---

*"Fail closed. Sign everything. Anchor everything. Settle before you post. Post before you pay. Pay before you publish."*
