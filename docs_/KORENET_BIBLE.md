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

## Appendix A — Full Module Catalogue (158 .NET Service Modules)

Every name below is a `*.Module/` assembly in `KoreNet.Solution.sln`. Each module ships a `Program.cs`, a `Dockerfile`, an `appsettings.json`, and (where applicable) `Protos/` + `Services/` + `Controllers/`. Modules marked **(sovereign)** may only be invoked with a `LICK-SOVEREIGN` or higher envelope.

### A.1 Gateway, Core & Shared Infrastructure
| Module | Purpose |
|---|---|
| `ALIE.Module` | Autonomous ledger intelligence engine — feeds reconciliation + anomaly signals into Sentinel. |
| `ApiKoreMesh.Module` | REST/gRPC surface over the Kore Mesh fabric. |
| `Extensions.Module` | Shared C# extension methods used across the `*.Module` family. |
| `One.KoreNet.Module` | Unifying facade — single-point wiring for the 272-service runtime (`SovereignRunAll`). |
| `Enterprise.Orchestration.Module` | Enterprise-tier orchestration (batched instruction + SLA evaluation). |
| `KoreOrchestrator.Module` / `KoreOrch.Module` | Kore Orchestrator workflow state machine (`orchestrator.korenet.cloud`). |

### A.2 Rails, Bridges & Messaging
| Module | Purpose |
|---|---|
| `SwiftGateway.Module` | SWIFT FIN / SWIFTNet adapter (MT103/MT202/MT940/MT950). |
| `KoreISO20022.Module` | Pain / Pacs / Camt serialisation + validation. |
| `KoreBridge.Module` | Universal ISO 20022 + cross-rail bridge (see `Infrastructure/k8s/korenation/bridges/`). |
| `RTGSConnector.Module` | RTGS gateway for SARB SAMOS / TARGET2 / CHAPS / Fedwire. |
| `Rails.Module` / `RailSync.Module` | Canonical rail registry + rail-state sync. |
| `MessagingRail.Adapters.Module` | Adapter layer: SWIFT, ISO, domestic rails to `payment-channel`. |
| `AzureEventGrid.Integration.Module` | Event Grid publisher + subscriber (cross-cluster fanout). |
| `SignalR.Integration.Module` | Live push-streams to `ops.korenet.cloud` + CardManagementPortal. |

### A.3 Settlement, Reconciliation & Finality
| Module | Purpose |
|---|---|
| `AtomicSettlement.Module` | DVP / PVP atomic settlement primitives. |
| `AtomicSwap.Module` | Cross-chain / cross-rail atomic swap engine. |
| `SettlementClearing.Module` | Clearing-house orchestration (SAMOS / STRATE / DTCC). |
| `PaymentFinality.Module` | Finality attestation (irreversible after N confirmations). |
| `PaymentReconciliation.Module` | Five-layer reconciliation engine — feeds Drift Score. |
| `PaymentDiagnostics.Module` | Forensic replay + post-mortem tooling. |
| `KoreNet.SAPaymentVisibility.Module` | South African (SARB + SA Banks) payment visibility plane. |
| `KoreReconcile.Module` | Scheduler + batch reconciliation pipelines. |

### A.4 Vaults, Escrow, Liquidity & Treasury
| Module | Purpose |
|---|---|
| `KoreVault.CreditReconciliation` | Vault credit reconciliation + position attestation. |
| `KoreVault.Module` | Sovereign Vault container (institutional liquidity). |
| `KoreVaultDAO.Module` | DAO governance over Vault operations (M-of-N). |
| `KoreSafe.Module` | Cold-storage tier (offline, HSM-gated). |
| `SovereignEscrow.Module` **(sovereign)** | Escrow contracts for sovereign-tier transfers. |
| `Escrow.Module` | Standard escrow contracts per payment layer. |
| `PayLocksX.Module` | Threading-aware vault locking. |
| `PayBlockX.Module` | Vault blocking / withdrawal gating. |
| `ExchangeLiquidity.Module` | Cross-exchange liquidity aggregation. |
| `LiquidityCard.Module` | Card-tier liquidity container. |
| `MoneySupply.Module` | Money-supply accounting + issuance controls. |
| `Treasury.Module` | Treasury accounts + cash-management ops. |
| `KoreTreasury.Module` | KoreNation sovereign treasury (production accounts). |
| `NostroManagement.Module` | Nostro / Vostro account registry + position tracking. |
| `ULL.Module` | Universal Liquidity Ledger (`docs/ULL.md`). |
| `LICK.Module` | HMAC-SHA256 signing envelope (21 variants). |
| `LICKSovereign.Module` **(sovereign)** | Sovereign-tier LICK operations (`LICK-SOVEREIGN_SEAL`). |

### A.5 Cards, Tokens, Accounts & IBAN
| Module | Purpose |
|---|---|
| `KoreCard.Module` | Card issuance + lifecycle. |
| `KoreCardGateway.Module` | Card-rail gateway (Visa / Mastercard / regional schemes). |
| `KoreCardOrchestrator.Module` | Card orchestration workflows (issuance → activation → transaction). |
| `CardManagementPortal.Module` | BFF + admin portal for card ops. |
| `CardProcessor.Module` | Transaction processor (auth + clearing). |
| `CardCorrespondence.Module` | Card scheme correspondence + dispute flows. |
| `CardTokenVault.Module` | Token-vault for PCI-scoped card data. |
| `KoreVirtualCardManager.Module` | Virtual-card lifecycle + dynamic credentials. |
| `KoreNet.AccountsOrchestrator.Module` | Account lifecycle orchestration. |
| `UnifiedAccountView.Module` | Unified view across fiat, crypto, vault, card tiers. |
| `KoreS2SIBAN.Module` | Service-to-service IBAN allocation + validation. |
| `TokenLaunch.Module` / `Tokenization.Module` | Token launch + tokenisation rails. |
| `NFT.Module` | NFT issuance (used for passport & citizenship badges). |
| `M1TokenDeployment.Module` | M1 (central-bank-money tier) token deployment. |

### A.6 Chain, Bridges & DeFi
| Module | Purpose |
|---|---|
| `KoreChain.Module` | Tendermint BFT chain — 7 validators. |
| `KoreChain.Orchestration.Module` | Chain lifecycle orchestration. |
| `ChainDeployment.Module` | Chain-bootstrap + validator onboarding. |
| `BridgeDeployment.Module` | Cross-chain bridge deployment. |
| `SmartContractDeployment.Module` / `SmartContracts.Module` | Escrow, Payment, Settlement, KIP smart contracts. |
| `KoreDex.Module` / `KoreExchange.Module` | DEX + CEX facing trading. |
| `Binance.Module` / `Kraken.Module` / `OKX.Module` | Exchange connectors. |
| `Stablecoin.Module` | Stablecoin issuance + redemption. |
| `FlashLoan.Module` / `FlashMint.Module` | Atomic flash-loan + flash-mint primitives. |
| `BitcoinService.Module` | BTC rail + UTXO support. |
| `BlockchainMonitor.Module` | Multi-chain monitor + reorg watcher. |
| `CryptoHostService.Module` | Crypto custody host service. |
| `KoreTradeX.Module` | Institutional trading surface. |

### A.7 Identity, Passport, Compliance & Regulatory
| Module | Purpose |
|---|---|
| `KoreID.Module` | Sovereign identity (user + entity + bank). |
| `KorePassport.Module` | Global Passport issuer (see KoreNation §5). |
| `KoreAudit.Module` | Audit trail + evidence store. |
| `KoreGuard.Module` | Preflight guard rails + policy enforcement. |
| `KoreNet.JPM.Genesis.Module` | JPM Genesis integration. |
| `JPM.Module` / `JPMPrimevalSource.Module` | JPM connectors + primeval-source adapter. |
| `RegulatoryGateway.Module` | Gateway to external regulators + filings. |
| `Validation.Module` | Structural, semantic + compliance validation. |
| `Compliance/*` | Compliance family (12 frameworks — see Appendix F). |

### A.8 Governance, Risk & Assurance
| Module | Purpose |
|---|---|
| `Sentinel.Module` / `Sentinel.Core` | Real-time risk + security enforcement. |
| `Sentinel.Escalation.Module` | Escalation engine (tiered alerts + DLQ). |
| `Sentinel.Inbound.Module` | Inbound alert intake. |
| `Sentinel.Persona.Module` | Persona-aware enforcement (Benjii / Livinci / Watchdog). |
| `SentinelLiveMonitor.Module` | Live monitoring surface. |
| `SentinelWebApi` / `Sentinel.ForceClear` | Web API + force-clear escalation flow. |
| `KoreSentinel.Module` | KoreNet-tier Sentinel facade. |
| `GBCC.Module` / `GBCC.PerBankAutomation.Module` | Global Banks Control Center + per-bank automation. |
| `GSSC.Module` | Global Sovereign Security Center. |
| `KORS.GoLive.Module` | Kore Omega Readiness System — 24-phase Go-Live. |
| `KCSA.Module` | Kore Central Security Assurance. |
| `KESF.Module` | Kore Enterprise Security Framework. |
| `DeadManSwitch.Module` | Dead-man switch (auto-halt on missing heartbeat). |
| `Watchdog.Module` | Compliance watchdog persona. |
| `MLG.AnomalyHunt.Module` | ML anomaly hunter — feeds Sentinel + Hummingbird. |
| `Hummingbird.Module` | AI-driven behavioural monitor + sniff-trace. |
| `SniffSniff.Module` | Network + traffic sniff-trace monitor. |
| `Quest.Module` | Q.U.E.S.T. engine — Benjii / Admiral Togo / Captain Benton / King Kong / Hachiko command surface. |

### A.9 Mesh, Observability, Monitoring & AI
| Module | Purpose |
|---|---|
| `GlobalMesh.Module` | Global Infinity Mesh registry. |
| `KoreMesh.Module` | Kore-tier mesh fabric. |
| `SatelliteMesh.Module` | QuantumSatelliteMesh — quantum-resistant satellite overlay. |
| `OmniView.Module` / `OmniView` | Multi-tier visibility (UV / Omnivision). |
| `Monitoring.Module` | Prometheus + Grafana + log sinks. |
| `InspectorGadget.Module` | Inspector portal — integrates Sentinel / MASS / Quest personas. |
| `KoreAI.Integration.Module` | KoreAI orchestration. |
| `DevinAI.Integration.Module` | Devin AI integration surface. |
| `AzureAIFoundry.Module` | Azure AI Foundry integration. |
| `NvidiaAIFoundry.Integration.Module` | NVIDIA AI Foundry integration. |
| `MicrosoftFabric.Integration.Module` | Microsoft Fabric data-integration surface. |
| `KorePulse.Module` | Poll-frequency engine (`F_p = max(F_min, ln(T_24h + 1) / α)`). |
| `KoreRecognition.Module` | Recognition + KYC surface. |
| `KoreOracle.Module` | Price / FX / market-data oracle. |
| `FinancialDataProviders.Module` | External data-provider adapters. |
| `FX.Module` | FX conversion engine. |

### A.10 Specialist, Sovereign, and Ecosystem
| Module | Purpose |
|---|---|
| `KoreNation.Module` **(sovereign)** | Sovereign layer — see `KORENATION_BIBLE.md`. |
| `KoreGlobal.Module` | Global registry for sovereign + cross-border constructs. |
| `GeneralBenjii.CommandCenter.Module` **(sovereign)** | Benjii Command Center — strategic authority surface. |
| `GeneralBenjii.Allocation.Module` **(sovereign)** | Benjii resource-allocation surface. |
| `InternationalReceptors.Module` | International receptor registry. |
| `CorridorManagement.Module` | Corridor registry + corridor SLA engine. |
| `GenesisBlock07.Module` | Genesis Block 07 activation pipeline (`docs/Genesis_Block_07_Architecture.md`). |
| `IFICH.Module` | International Financial Integration Clearing House. |
| `KMA.Module` / `UAL.Module` / `UCC.Module` / `UFG.Module` / `UMA.Module` / `USA.Module` | Kore Multi-jurisdiction / Universal Attribution / Coordination / Framework / Management / Settlement Assurance. |
| `Sahara.Module` | Sahara (Africa-focused) corridor service. |
| `Supersonic.Module` | Supersonic settlement accelerator. |
| `QuantumHandshake.Module` | Quantum-resistant handshake layer. |
| `KoreRouter.Module` | Rail routing engine (`RailDispatcher`). |
| `KoreSwiftNet.Module` | KoreNet-branded SWIFTNet facade. |
| `KoreSshDelivery.Module` | Secure SSH-channel message delivery. |
| `KoreTunnel.Module` | Cross-cluster VPN / tunnel layer. |
| `KoreValues.Module` | Value-type registry (ISO 4217 + crypto + token). |
| `KoreNext.Module` / `KoreNow.Module` | Next-cycle + real-time settlement surfaces. |
| `KorePay.Module` / `KorePayX.Module` | Pay + Pay Extended (institutional). |
| `KorePaymentMirror.Module` | Mirror ledger — verification-only replica. |
| `KoreLedger.Module` | Canonical ledger engine. |
| `KoreQuantum.Module` | Quantum-resistant crypto layer. |
| `KoreDoctor.Module` | Self-healing + diagnostics persona. |
| `KoreOps.Module` | Operator plane (`ops.korenet.cloud`). |
| `NodeManagement.Module` | Validator + node lifecycle. |
| `ToggleManagement.Module` | Feature-flag + runtime toggle registry. |
| `OnOffRamp.Module` | On/off fiat ramp. |
| `Banking.Module` / `Banks.Module` | Bank registry + bank profile store. |
| `CoreBanking.Connectors.Module` | Core-banking-system adapters (Temenos / Finacle / FIS / TCS BaNCS). |
| `EmiratesIslamicBank.Module` | EIB specific connector. |
| `Teams.Integration.Module` / `MSTeamsNotification.Module` | Teams notifications + escalation. |
| `Integrations.Module` | Generic integration facade. |

> The authoritative list is produced by `dotnet sln list KoreNet.Solution.sln`. The set above is exhaustive at v7.7.7 but **may grow** — the **272-service** total always includes every `*.Module/`, plus `korenet_infrastructure/` (Python), the Go/Helm control plane, `KoreNation.Module`, and `Infrastructure/k8s/korenation/` workloads.

---

## Appendix B — Per-Layer Escrow Contract Catalogue

Each of the 6 payment layers is protected by a dedicated escrow smart contract. Contracts are deployed on KoreChain (not external Ethereum — see `CHANGELOG-korechain-anchoring.md`). They are invoked by `Escrow.Module` and their state is mirrored on the `settlement-channel` Fabric channel.

| Layer | Contract | Purpose | Unlock condition |
|---|---|---|---|
| 1. Account Validation | `EscrowAccountValidation` | Holds funds while sender + receiver accounts are validated. | Both accounts validated + KYC green + not on OFAC/UN/EU sanction list. |
| 2. Settlement Posting | `EscrowSettlementPosting` | Holds funds during settlement message generation. | ISO 20022 / MT message generated + LICK-signed + UETR anchored. |
| 3. Ledger Posting | `EscrowLedgerPosting` | Holds funds during double-anchoring. | Relational ledger row + KoreChain anchor commit both confirmed. |
| 4. Merge & Reconcile | `EscrowMergeReconcile` | Holds funds while 5-layer reconciliation runs. | Drift Score = 0 across all five ledger layers. |
| 5. Payment Execution | `EscrowPaymentExecution` | Holds funds during rail execution. | Rail acknowledgement received + finality reached. |
| 6. Product Integration | `EscrowProductIntegration` | Holds funds during downstream product posting. | Product (vault / card / treasury) reports POSTED. |

Every contract supports four operations: `initialize`, `progress`, `rollback`, `finalize`. Every operation emits a `settlement-channel` event with the UETR + LICK envelope. A **rollback at any layer** unwinds all prior layers atomically.

---

## Appendix C — Fabric Channel Catalogue

All inter-module communication is routed through Hyperledger Fabric channels managed by `Common.Fabric`.

| Channel | Purpose | Primary producers | Primary consumers |
|---|---|---|---|
| `microservice-comm` | Request/response inter-module traffic. | Every module | Every module |
| `transaction-channel` | Raw transaction events. | `KoreNet.API`, `KoreLedger` | `Sentinel`, `Hummingbird`, `KoreReconcile` |
| `settlement-channel` | Settlement + escrow state transitions. | `AtomicSettlement`, `Escrow`, `PaymentFinality` | `KoreVault`, `Treasury`, `Sentinel` |
| `compliance-channel` | Compliance decisions + regulator filings. | `Validation`, `Compliance/*`, `RegulatoryGateway` | `Sentinel`, `KoreAudit`, `GBCC` |
| `notification-channel` | Sovereign broadcasts + operator alerts. | `KoreNation`, `Sentinel`, `KoreOps` | All 272 services |
| `krpt-channel` | KoreNet Reporting + Proof-of-Truth feed (short name: `krpt`). | `KoreAudit`, `KoreLedger`, `KoreChain` | `OmniView`, `Monitoring`, regulators |

Channels are **append-only**, **double-anchored** (Fabric log + KoreChain), and **LICK-envelope-gated**. Replay is possible via `Common.Fabric/Services/ChannelReplayService`.

---

## Appendix D — Rails Catalogue (15 production rails)

| # | Rail | Messaging standard | Settlement window | Gateway module |
|---|---|---|---|---|
| 01 | SWIFT FIN | MT103 / MT202 / MT940 / MT950 | T+0 – T+2 | `SwiftGateway.Module` |
| 02 | SWIFTNet / gpi | ISO 20022 pacs.008 / pacs.009 | T+0 – T+1 | `SwiftGateway.Module` + `KoreISO20022.Module` |
| 03 | TARGET2 | ISO 20022 | Real-time | `RTGSConnector.Module` |
| 04 | FEDWIRE | Fedwire Funds Service | Real-time | `RTGSConnector.Module` |
| 05 | CHAPS (UK) | ISO 20022 | Real-time | `RTGSConnector.Module` |
| 06 | SARB SAMOS (ZA) | ISO 20022 | Real-time | `RTGSConnector.Module` + `KoreNet.SAPaymentVisibility` |
| 07 | SEPA (EU) | ISO 20022 pain/pacs | T+0 – T+1 | `KoreISO20022.Module` |
| 08 | CIPS (CN) | ISO 20022 | T+0 – T+1 | `KoreBridge.Module` |
| 09 | NPP (AU) | ISO 20022 | Real-time | `KoreBridge.Module` |
| 10 | Faster Payments (UK) | ISO 8583 → ISO 20022 | Real-time | `KoreBridge.Module` |
| 11 | UAE AAI / UAE-FTS | ISO 20022 | Real-time | `KoreBridge.Module` |
| 12 | BTC / Lightning | BTC RPC | 10 min / instant | `BitcoinService.Module` |
| 13 | EVM (ETH / BSC / Polygon) | JSON-RPC | 12 – 60 s | `BlockchainMonitor.Module` |
| 14 | Solana | RPC | <2 s | `BlockchainMonitor.Module` |
| 15 | Stablecoin corridor (USDT / USDC / DAI) | KoreChain + EVM | <2 s | `Stablecoin.Module` + `KoreBridge.Module` |

Every rail is registered in `Rails.Module` and announced via `RailSync.Module`. Dispatch is owned by `KoreRouter.Module` (`RailDispatcher`). A rail is **not enabled** until `KORS.GoLive` has signed it in Phase 09 `RAIL_GOLIVE`.

---

## Appendix E — Primary Production Corridors

| Corridor | Hub | Participants | Currencies |
|---|---|---|---|
| ZA ↔ EU | Investec `IVESZAJJ` (`77762534AM-519`) | Investec · Standard Bank · ABSA · Capitec · Citi DE · Deutsche Bank | ZAR · EUR · USD |
| ZA ↔ US | Investec → Citi New York | Investec · Citi · JP Morgan | ZAR · USD |
| ZA ↔ CN | Sahara + KoreBridge CIPS | Investec · Bank of China · ICBC | ZAR · CNY · USD |
| EU ↔ US | Citi London → Citi NY | Citi · JP Morgan · HSBC | EUR · USD · GBP |
| UAE ↔ ZA | Emirates Islamic ↔ Investec | EIB · Investec · Capitec | AED · USD · ZAR |
| USDT corridor | KoreChain + Vale Liquidity Bridge | Investec · Citi · Capitec · JPM · BOC | USDT · USDC · USD |
| BTC payout corridor | KoreChain + BTC node | Investec · OVEX | BTC · ZAR · USD |

Corridors are declared in `CorridorManagement.Module` and allocated to nostro accounts via `NostroManagement.Module`. Every corridor ships an SLA + LICK-variant requirement.

---

## Appendix F — APO Pipeline, Drift Score & Hub-Node Invariant

### F.1 APO State Machine (per-UETR)
```
Visible  →  Available  →  Clearing  →  Cleared  →  Spendable
  │           │             │           │            │
  │           │             │           │            └─ funds posted to destination product layer (vault / card / account)
  │           │             │           └─ post-finality + reconcile OK
  │           │             └─ finality in progress (rail / chain)
  │           └─ credits tracked by hub node, not yet finalised
  └─ UETR anchored on KoreChain, hub-node has seen the instruction
```

State transitions are **gated** by: governance evaluation (12B + 3Ω), escrow contract confirmations (Appendix B), Drift Score = 0, and LICK-signed envelopes. A UETR that does not reach `Spendable` within the rail SLA is flagged by `PaymentDiagnostics`.

### F.2 Drift Score — five-layer reconciliation
```
Drift(UETR) = Σ_i |layer_i(UETR).amount − canonical(UETR).amount|
  for i ∈ {relational, fabric, korechain, bank_core, korevault}
```
A non-zero drift triggers `KorePulse` re-poll (`F_p = max(F_min, ln(T_24h + 1) / α)`), then escalates to Sentinel if persistent for ≥ 2 cycles.

### F.3 Hub-node invariant (mandatory)
> **KoreNet communication must be connected to hub nodes for UETR approval.** Without hub-node connectivity the UETR system cannot observe incoming credits or outgoing debits. **System resync must route funds to the correct ledger-inventory layer** or settlement will stall in `Clearing`.

Hub-node topology is declared in `GlobalMesh.Module` + `KoreSentinel.Module`. Every hub node runs a KorePulse poller, an APO observer, and a Fabric `transaction-channel` subscriber. A hub loss triggers an **auto-halt** via `DeadManSwitch.Module`.

---

## Appendix G — LICK Envelope Specification

### G.1 Envelope shape
```json
{
  "lick_version": "7.7.7",
  "variant": "LICK-SOVEREIGN_SEAL",
  "issued_at": "2026-04-19T13:45:00Z",
  "expires_at": "2026-04-19T13:50:00Z",
  "issuer":   "korenet.api:prod",
  "subject":  "uetr:<36-char UETR>",
  "policy":   "12B+3Ω",
  "payload_sha256": "…",
  "signature": "HMAC-SHA256(body, LICK_HMAC_KEY_<VARIANT>)"
}
```

### G.2 Key registry
| Key env-var | Holder | Used for |
|---|---|---|
| `LICK_HMAC_KEY` | Platform-wide | Standard production enforcement. |
| `LICK_KEY_BWM` | Bryan Wayne Maiden | 4-signatory sovereign quorum. |
| `LICK_KEY_BENJII` | General Benjii | 4-signatory sovereign quorum + Benjii Command Center. |
| `LICK_KEY_GOVERNOR` | Governor | 4-signatory sovereign quorum. |
| `LICK_KEY_SOCIETY` | Kore Society | 4-signatory sovereign quorum. |
| `LICK_DISSOLUTION_KEY` | Sovereign auditor | LICK-DISSOLUTION (eternal revoke operation). |

Keys are held in Azure Key Vault `koreconfigsa` + HSM. Rotation is sovereign-only (`LICK-SOVEREIGN` minimum). Missing or invalid key → `401 LICK_REQUIRED` (never `500`).

### G.3 Minimum LICK tier per operation class
| Operation class | Minimum variant |
|---|---|
| Read-only queries | `LICK-STANDARD` |
| Retail transfer | `LICK-ENHANCED` |
| Institutional vault transfer | `LICK-SOVEREIGN` |
| Cross-border + rail dispatch | `LICK-MILITARY` |
| Treasury activation / Nostro movement | `LICK-MILITARY` |
| Governance proposal execution | `LICK-SOVEREIGN` |
| Eternal seal / Go-Live Phase 23 | `LICK-SOVEREIGN_SEAL` |
| Dissolution / revocation | `LICK-ETERNAL` |

---

## Appendix H — UETR Lifecycle (36-char, no hyphens)

```
[Generate] ──▶ [Anchor on KoreChain] ──▶ [Register with Hub-Node]
    │              │                          │
    │              │                          │
    ▼              ▼                          ▼
[Fabric log]   [KoreLedger row]          [APO observer]
                              │
                              ▼
[Governance 12B+3Ω] ──▶ [Escrow L1…L6] ──▶ [Rail dispatch] ──▶ [Finality]
                              │
                              ▼
                  [5-layer reconcile] ──▶ [Spendable]
```

- **Format:** exactly 36 characters, `[A-Z0-9]{36}`, no hyphens.
- **Generation:** `Common.Fabric/Services/UetrAnchorService`.
- **Immutability:** once anchored, the UETR is frozen — any modification is a new UETR + linked by `parent_uetr`.
- **Lookup:** `KoreNet.API` exposes `GET /api/transfer/status/{uetr}` (alphanumeric only).

---

## Appendix I — Vault Mechanics

### I.1 KoreVault position model
```
Vault = { vault_id, owner_id, currency, balance, locked, pending_in, pending_out, multisig(M, N), policy_ref }
```

### I.2 PayLockX threading-aware locking states
```
UNLOCKED  ─▶  SOFT_LOCKED  ─▶  HARD_LOCKED  ─▶  PAYLOCK_X  ─▶  (release | escalate)
```
- `SOFT_LOCKED`: held for a single-threaded operation (e.g., balance validation).
- `HARD_LOCKED`: held for a multi-step workflow (e.g., 6-layer payment).
- `PAYLOCK_X`: sovereign lock — released only by M-of-N multisig or `LICK-SOVEREIGN_SEAL`.

### I.3 PayBlockX withdrawal gating
Withdrawals are gated by:
- `policy_ref` (governance + compliance),
- `balance ≥ amount + reserved`,
- `multisig(M of N)` where `M, N` are vault-specific (default `2-of-3` for institutional, `3-of-5` for sovereign),
- `LICK` variant ≥ vault minimum,
- Sentinel risk-score ≤ configured threshold.

### I.4 Multisig validation
```
V_auth = 1  if  Σ_{j=1..N} ( S_j * K_j ) ≥ M  else  0
```
Where `S_j` is the j-th signer's signature validity bit, `K_j` is their key weight. Vault operation proceeds only if `V_auth = 1`.

### I.5 LICK extraction (liquidity withdrawal)
`POST /api/transfer/lick-extraction` — withdraws liquidity from a Sovereign Vault with:
1. `LICK-SOVEREIGN` envelope,
2. 4-signatory quorum signature set,
3. `PayLockX` → `HARD_LOCKED` → `PAYLOCK_X` state transition,
4. KoreChain anchor,
5. Escrow Layer 5 execution.

---

## Appendix J — KIP (KoreNet Integration Protocol)

KIP is the cross-institution reconciliation + reporting protocol used for ledger resync, bank-side reporting, and audit feeds. KIP operates on the `krpt-channel` Fabric channel.

Stages:
```
01 HANDSHAKE         — mutual-auth (JWT + LICK) between KoreNet and bank edge.
02 CAPABILITY_PROBE  — capability exchange (MT / ISO / gpi / RTGS / crypto).
03 STATE_SNAPSHOT    — bank pushes its current account snapshot to KoreLedger.
04 DIFF_CALCULATION  — KoreNet computes diff vs. canonical ledger (Drift Score).
05 RESYNC_PLAN       — KoreNet issues a resync plan (target ledger layers).
06 LEDGER_INVENTORY  — funds are routed to correct ledger-inventory layer.
07 PROOF_OF_TRUTH    — KoreChain anchor is emitted; bank signs + mirrors.
08 SETTLEMENT_POST   — outstanding items are settled via escrow L1–L6.
09 REPORTING         — signed reconciliation report + audit PDF generated.
10 CLOSE             — KIP session closed; session anchored to `krpt-channel`.
```

KIP is **not** a real-time rail — it is the governance + reconciliation protocol that **unblocks** real-time rails when edges drift.

---

## Appendix K — Master Prompt REV 7.7.7 (authority doctrine)

Master Prompt REV 7.7.7 is the authority-configuration doctrine that establishes **KoreNet as the single source of truth** for financial data, ledger state, and transaction records. Under Master Prompt REV 7.7.7:

1. **Legacy-system supersedure.** Any legacy core-banking / messaging / ledger that conflicts with KoreNet is superseded. The canonical ledger is KoreNet's (Appendix F).
2. **Go-Live notice.** Every participant bank receives a signed Go-Live notice after Phase 22 (`KORE_NATION_BROADCAST`). The notice revokes legacy authority and re-points the bank at KoreNet.
3. **Sentinel enforcement.** Sentinel policies are reconfigured post-REV to **fail-closed** on any bank edge still asserting legacy authority.
4. **Authority revocation.** `LICK-DISSOLUTION` is used to revoke authority from legacy systems; the revocation is anchored on KoreChain and mirrored to `krpt-channel`.
5. **Irreversible after Phase 23.** Once the eternal seal is committed, REV 7.7.7 cannot be rolled back by any subsystem.

---

## Appendix L — Go-Live Phase-by-Phase Doctrine (24 phases)

| # | Phase | What it does | Success invariant |
|---|---|---|---|
| 01 | `PRE_GOLIVE_SIMULATION_PURGE` | Sweeps every service for simulation flags + dry-run paths. | Zero `IsSimulation=true`. |
| 02 | `PRODUCTION_MODE_ENFORCEMENT` | Sets `MODE=PRODUCTION`, `SovereignOverride=TRUE`, `GodMode=TRUE`. | All services report `PRODUCTION`. |
| 03 | `SOVEREIGN_IDENTITY_GOLIVE` | Issues Global Passports + KoreID bindings for every bank edge. | Every edge has a Passport + KoreID. |
| 04 | `GBCC_GOLIVE` | Activates Global Banks Control Center + per-bank automation. | `GBCC=ARMED`. |
| 05 | `SENTINEL_LIVE_FIRE` | Live-fire Sentinel enforcement across all channels. | `Sentinel=ARMED`. |
| 06 | `KORS_READINESS_CHECK` | KORS verifies all 272 services report `READY`. | `KORS=GREEN`. |
| 07 | `TREASURY_PRODUCTION_ACTIVATION` | Arms production treasury accounts (see KoreNation §10). | Every treasury connector `simulation=false`. |
| 08 | `GODMODE_AUTONOMOUS_ACTIVATION` | Activates autonomous orchestration (50-concurrency workers). | `GlobalAutonomyState=ACTIVE`. |
| 09 | `RAIL_GOLIVE` | Enables all 15 production rails (Appendix D). | Every rail `status=LIVE`. |
| 10 | `NOSTRO_GOLIVE` | Activates Nostro / Vostro positions. | Every nostro `status=FUNDED`. |
| 11 | `CORRIDOR_GOLIVE` | Enables all production corridors (Appendix E). | Every corridor SLA declared. |
| 12 | `LEDGER_GOLIVE` | Seals the canonical ledger + ULL. | Ledger is `read-write`, anchored. |
| 13 | `BLOCKCHAIN_GOLIVE` | Boots KoreChain BFT + universal bridges. | 7 validators, 9 bridges green. |
| 14 | `COMPLIANCE_GOLIVE` | Loads the 12 frameworks (FATF_2025 … BIS_IOSCO). | All 12 `ENFORCED`. |
| 15 | `OMNIVISION_GOLIVE` | Brings up OmniView / UV visibility. | UV dashboards live. |
| 16 | `AIML_GOLIVE` | Activates Livinci + Invisible Hand + Hummingbird + Sentinel AI. | All 8 personas `OPERATIONAL`. |
| 17 | `ENTERPRISE_GOLIVE` | Enterprise orchestration + SLA evaluator. | SLA engine green. |
| 18 | `WORLD_EXPERT_GOLIVE` | Activates `world_expert_level` capability flag. | Capability `true`. |
| 19 | `PAYMENT_FACTORY_GOLIVE` | Ignites payment factory (retail + wholesale + card). | Factory throughput nominal. |
| 20 | `OMEGA_CELESTIAL_GOLIVE` | Enables Omega + Celestial sovereign flags. | `celestial_sovereign=true`. |
| 21 | `SOVEREIGN_RUN_ALL_GOLIVE` | `One.KoreNet.SovereignRunAll` boots every one of 272 services. | 272/272 live. |
| 22 | `KORE_NATION_BROADCAST` | Broadcast sovereign Go-Live to every service + bank. | All edges acknowledge. |
| 23 | `ETERNAL_GOLIVE_SEAL` | Commits the 4-signatory eternal sovereign seal. | **Irreversible**. |
| 24 | `POST_GOLIVE_VERIFICATION` | Post-verification + emits Final Pack + proof bundles. | Evidence PDFs + chain proofs sealed. |

Every phase is LICK-signed (sovereign tier for Phases 07, 21, 23), logged to `notification-channel`, and emits an evidence PDF in the locked-in Kore Collective template.

---

## Appendix M — AWS / Azure / Terraform Parity

KoreNet ships an opinionated multi-cloud deployment surface:

| Concern | Azure (primary) | AWS (parity) | GCP (parity) |
|---|---|---|---|
| Container registry | `korenetsacr.azurecr.io` | ECR `korenet/*` | Artifact Registry `korenet/*` |
| Kubernetes | AKS `akskoreneet` | EKS `korenet-eks` | GKE `korenet-gke` |
| Secrets | Azure Key Vault `koreconfigsa` + HSM | AWS KMS + Secrets Manager | GCP Secret Manager + HSM |
| Queues | Azure Service Bus (`korenet-instructions`, `korenet-uv-reconciliation`, `korenet-escalations`) | SQS / SNS mirrors | Pub/Sub mirrors |
| Event fabric | Azure Event Grid | EventBridge | Eventarc |
| Observability | Azure Monitor + App Insights | CloudWatch + OpenTelemetry | Cloud Monitoring + OpenTelemetry |
| Database | Azure PostgreSQL Flexible Server | RDS PostgreSQL | Cloud SQL PostgreSQL |
| Cache | Azure Cache for Redis | ElastiCache Redis | Memorystore |
| Identity | Entra ID + LICK | IAM + LICK | Cloud IAM + LICK |

Terraform modules under `Infrastructure/terraform/` ship both Azure (`azurerm`) and AWS (`aws`) implementations and are selected by a single `cloud` variable. GCP is community-preview.

---

## Appendix N — Operator Runbook Index

| Runbook | Path |
|---|---|
| Sentinel operator procedures | `docs/SentinelOpsPlaybook.md` |
| Sentinel quick reference | `docs/SentinelOpsQuickRef.md` |
| Genesis Block 07 activation | `docs/Genesis_Block_07_Architecture.md` |
| Governance pipeline (12B + 3Ω) | `docs/GOVERNANCE_PIPELINE.md` |
| Universal Liquidity Ledger | `docs/ULL.md` |
| KORS Go-Live operator | `KORS.GoLive.Module/README.md` |
| KoreChain validator ops | `Infrastructure/k8s/korenation/korechain/statefulset-advanced.yaml` + `KoreChain.Orchestration.Module/README.md` |
| AKS umbrella deploy | `.agents/skills/aks-deployment/SKILL.md` |
| Portal testing | `.agents/skills/testing-portals/SKILL.md` |
| Vault PDF testing | `.agents/skills/testing-vault-pdfs/SKILL.md` |
| Infrastructure testing | `.agents/skills/testing-korenet-infrastructure/SKILL.md` |
| NCD pack testing | `.agents/skills/ncd-pack-testing/SKILL.md` |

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
