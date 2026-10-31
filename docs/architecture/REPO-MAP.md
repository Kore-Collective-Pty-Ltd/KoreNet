# KoreNet Repository Map

> Generated: 2026-05-11 — Source-of-truth structural index for all AI agents and engineers.

---

## Solutions

| Solution file | Primary scope |
|---|---|
| `KoreNet.Solution.sln` | **Canonical** — all root-level modules, Common.Fabric, shared libs |
| `Sentinel.sln` / `Sentinel.Linux.sln` | Sentinel standalone build |
| `KoreNet.Correspondent.sln` | Correspondent sub-system |
| `KoreEcoSystem.sln` | KoreEcoSystem micro-repo bundle |
| `OmniView.sln` | OmniView standalone |
| `OmegaOmega.KoreNet.sln` | OmegaOmega portal module |

---

## Module Folders (root-level `*.Module` pattern)

Modules at repo root follow: `{Name}.Module/{Name}.Module.csproj`  
`Microsoft.NET.Sdk.Web`, `net10.0`, `DependencyInjection.cs`, `Program.cs`, `Controllers/`, `Services/`, `Models/`

| Folder | Description |
|---|---|
| `KoreNet.API/` | Authorised ingress plane for regulated instructions (YARP gateway) |
| `KoreOrchestrator.Module/` | Decomposes abstract intent → deterministic actions |
| `KoreSettlement.Module/` | SWIFT MT + ISO 20022 MX dispatch, ACK, finality |
| `Sentinel.Core/` | Sentinel evidence engine + halt authority |
| `Sentinel.Module/` | Sentinel module host |
| `Sentinel.Escalation.Module/` | Escalation pipeline |
| `Sentinel.ForceClear/` | Force-clear engine |
| `Sentinel.Inbound.Module/` | Inbound message handler |
| `LICK.Module/` | LICK signing module |
| `LICKSovereign.Module/` | Sovereign LICK variant |
| `LICKCLI/` | CLI for LICK operations |
| `OmniView.Module/` | OmniView drift monitor |
| `KorePulse.Module/` | Real-time signal bus |
| `KoreVault.Module/` | Vault operations |
| `KoreVault.Master/` | Master vault |
| `KoreNation.Module/` | Nation entitlement engine |
| `KoreNation.Genesis.Module/` | Nation genesis |
| `KorePay.Module/` | Payment engine |
| `KoreSettlement.Module/` | Settlement coordinator |
| `KoreReconcile.*` | Reconciliation services |
| `SATOSHI.Settlement.Core/` | SATOSHI settlement core |
| `KoreAudit.Module/` | Audit trail |
| `KoreGuard.Module/` | Guard / gate enforcement |
| `KoreID.Module/` | Identity service |
| `KoreMesh.Module/` | Mesh connectivity |
| `KoreRouter.Module/` | Routing engine |
| **`KorePraetor.Module/`** | _(NEW)_ Human authority boundary & duress governance |
| **`KoreAegis.Module/`** | _(NEW)_ Liquidity shock absorber & moral priority kernel |
| **`KoreDiplomat.Module/`** | _(NEW)_ Inter-sovereign interface & treaty execution |
| **`KoreVeritas.Module/`** | _(NEW)_ Public truth & proof emission layer |

---

## Shared Libraries

| Project | Location | Purpose |
|---|---|---|
| `Common.Fabric` | `Common.Fabric/` | Core DI, IMessageBus, EventHub decorator, compliance, LICK, settlement truth |
| `Common.Fabric.Tests` | `Common.Fabric.Tests/` | Regression tests for Common.Fabric (including messaging) |
| `KoreNet.Common` | `KoreNet.Common/` | Shared utilities referenced by Common.Fabric |
| `KoreNet.Shared` | `KoreNet.Shared/` | Domain-shared types |
| `KoreNet.Sovereign.Core` | `KoreNet.Sovereign.Core/` | Sovereign core contracts |
| `KoreNet.Sentinel.Contracts` | `KoreNet.Sentinel.Contracts/` | Sentinel public contracts |
| `Fabric.Data` | `Fabric.Data/` | EF Core + gRPC Protos (korefabric.proto, omniversal_integration.proto) |
| `src/Common.Eventing` | `src/Common.Eventing/` | Eventing primitives |
| `src/KoreNet.Messaging` | `src/KoreNet.Messaging/` | Messaging abstractions |
| **`SovereignEnvelope`** | `SovereignEnvelope/` | _(NEW)_ Shared envelope contract + middleware + gRPC interceptor |
| **`ControlPlaneEvents`** | `ControlPlaneEvents/` | _(NEW)_ Control-plane event schema + publisher |
| **`FleetToolsClient`** | `FleetToolsClient/` | _(NEW)_ KoreNet Tools OpenAPI client (retry + idempotency + publishError) |

---

## DI Wiring — Where `AddCommonFabric` Lives

| File | Role |
|---|---|
| `Common.Fabric/DependencyInjection.cs` | `AddCommonFabric(IServiceCollection, IConfiguration)` — master DI method. Registers all shared services including `IMessageBus` (plain or EventHub-mirrored). |
| `Common.Fabric/Messaging/IMessageBus.cs` | Interface: `PublishAsync<T>`, `RequestAsync<T>`, `SubscribeAsync<T>`, `PublishVaultOperationAsync`, `PublishSecurityEventAsync` |
| `Common.Fabric/Messaging/EventHubMirroringMessageBus.cs` | Decorator: wraps `MessageBus` with fail-open Event Hub fan-out |
| `Common.Fabric/Messaging/KoreEventHubPublisher.cs` | Event Hub producer using `KoreEventHubOptions` |
| `Common.Fabric/Messaging/KoreEventHubOptions.cs` | Options: `KoreNet:EventHub:*` config section |
| Each `*.Module/Program.cs` | Calls `builder.Services.AddCommonFabric(builder.Configuration)` then `Add{ModuleName}Services()` |

---

## Helm Charts

| Directory | Chart name | Type |
|---|---|---|
| `infra/helm/korenet-umbrella/` | `korenet-umbrella` | Umbrella (depends on sentinel, orchestrator, ops) |
| `infra/helm/korenet-sentinel/` | `korenet-sentinel` | Service |
| `infra/helm/kore-orchestrator/` | `kore-orchestrator` | Service |
| `infra/helm/korenet-ops/` | `korenet-ops` | Service |
| `infra/helm/korenet-core/` | `korenet-core` | Service |
| `infra/helm/bank-overlays/` | `bank-overlays` | Service |
| `infra/helm/kors-golive/` | `kors-golive` | Service |
| `infra/helm/ingress-tls/` | `ingress-tls` | Infrastructure |
| `infra/helm/keyvault-csi/` | `keyvault-csi` | Infrastructure |
| `infra/helm/mtls/` | `mtls` | Infrastructure |
| **`infra/helm/kore-praetor/`** | `kore-praetor` | _(NEW)_ Service |
| **`infra/helm/kore-aegis/`** | `kore-aegis` | _(NEW)_ Service |
| **`infra/helm/kore-diplomat/`** | `kore-diplomat` | _(NEW)_ Service |
| **`infra/helm/kore-veritas/`** | `kore-veritas` | _(NEW)_ Service |

Umbrella chart: `infra/helm/korenet-umbrella/Chart.yaml` — add new services as dependencies.

---

## IaC (Bicep)

Location: `infra/bicep/` and `infra/`

| File | Purpose |
|---|---|
| `infra/main.bicep` | Top-level orchestrator |
| `infra/bicep/acr.bicep` | Azure Container Registry |
| `infra/bicep/keyvault.bicep` | Key Vault |
| `infra/bicep/servicebus.bicep` | Service Bus namespaces |
| `infra/bicep/servicebus-control-plane.bicep` | Control-plane and CRM card Service Bus topics, with dead-letter-enabled subscriptions |
| `infra/bicep/control-plane-identities.bicep` | Managed identities for control plane |
| `infra/bicep/logicapp_treasury_genesis_enforcer.bicep` | Existing Logic App |
| **`infra/bicep/logicapps-sentinel.bicep`** | _(NEW)_ Logic Apps: LA-SENTINEL-HALT, LA-DRIFT-BREACH, LA-ENVELOPE-FAIL, LA-SETTLEMENT-STALL |
| **`infra/bicep/eventhub-control-plane.bicep`** | _(NEW)_ Event Hub namespace + consumer groups |

CRM card infrastructure uses `infra/bicep/servicebus-control-plane.bicep` for
the existing namespace. It adds `korenet-card-applications`,
`korenet-card-approved`, `korenet-card-issued`, `korenet-card-activated`,
`korenet-card-transactions`, `korenet-card-settlements`, `korenet-card-disputes`,
and `korenet-card-errors`. Each receives the existing `control-plane`
subscription, with dead-lettering on expiration and filter errors and a bounded
delivery count. Topics use ten-minute duplicate detection; publishers must set
a stable message ID for retries. Lifecycle retention uses `decisionLogTtl`
(seven days by default); errors use `errorTopicTtl` (three days by default).
The namespace-provisioning module at `infra/bicep/modules/servicebus.bicep`
includes the same topic names but does not provision consumer subscriptions.
The alternative ASO manifest does not provision these card topics.

The existing `servicebus-control-plane.parameters.json` keeps its Key Vault
reference to `koreconfigsa`; no connection string or secret value belongs in
the templates. Review the full deployment changes before an approved rollout:
the control-plane template also manages existing topics, subscriptions, and
identity assignments. Topic provisioning alone does not establish CRM publisher
permissions, consumer processing, Teams notification delivery, or card issuance
readiness.

Logic App workflow definitions: `infra/logicapps/`

---

## Tests

| Project | Location | Type |
|---|---|---|
| `Common.Fabric.Tests` | `Common.Fabric.Tests/` | Unit + messaging regression |
| `KoreNation.Genesis.Tests` | `KoreNation.Genesis.Tests/` | Unit |
| `KoreBridge.Module.Tests` | `KoreBridge.Module.Tests/` | Unit |
| `Sentinel.Module.Tests` | `Sentinel.Module.Tests/` | Unit |
| `Sentinel.Escalation.Tests` | `Sentinel.Escalation.Tests/` | Unit |
| `Sentinel.ForceClear.Tests` | `Sentinel.ForceClear.Tests/` | Unit |
| `Sentinel.LedgerFinality.Tests` | `Sentinel.LedgerFinality.Tests/` | Unit |
| `KoreNet.Governance.Tests` | `KoreNet.Governance.Tests/` | Unit |
| `KorePaymentMirror.Module.Tests` | `KorePaymentMirror.Module.Tests/` | Unit |
| `KoreNet.Sovereign.Core.Tests` | `KoreNet.Sovereign.Core.Tests/` | Unit |
| `KoreNet.Teams.Tests` | `KoreNet.Teams.Tests/` | Unit |
| `KORS.GoLive.Module.Tests` | `KORS.GoLive.Module.Tests/` | Unit |
| `RailSync.Module.Tests` | `RailSync.Module.Tests/` | Unit |
| `Quest.Module.Tests` | `Quest.Module.Tests/` | Unit |
| `KMA.Module.Tests` | `KMA.Module.Tests/` | Unit |
| **`KorePraetor.Module.Tests/`** | _(NEW)_ | Unit — duress state machine |
| **`KoreAegis.Module.Tests/`** | _(NEW)_ | Unit — triage determinism |
| **`KoreDiplomat.Module.Tests/`** | _(NEW)_ | Unit — request contract |
| **`KoreVeritas.Module.Tests/`** | _(NEW)_ | Unit — VNO proof emission |
| **`SovereignEnvelope.Tests/`** | _(NEW)_ | Unit — envelope verify/sign, replay protection |

---

## CI/CD Workflows (`.github/workflows/`)

| File | Trigger | Scope |
|---|---|---|
| `ci.yml` | push/PR | Main build gate |
| `dotnet-build.yml` | push/PR | .NET build + test |
| `build-new-structure.yml` | push/PR | New module builds |
| `deploy-aks.yml` | manual/push main | AKS deployment |
| `deploy-aks-production.yml` | manual | Production AKS |
| `korenet-api-deploy.yml` | push | korenet-api rollout |
| `sentinel-api-deploy.yml` | push | Sentinel rollout |
| `sentinel-forceclear-build-deploy.yml` | push | ForceClear |
| `sentinel-inbound-worker-deploy.yml` | push | Inbound worker |
| `omniview-api-ci.yml` | push | OmniView |
| `sentinel-krpt-api-ci.yml` | push | KRPT API |
| `deploy-infra.yml` | manual | IaC deploy |
| `security.yml` | schedule | Security scan |
| `codeql.yml` | schedule | CodeQL analysis |

New modules are added to `dotnet-build.yml` and `deploy-aks.yml`.

---

## Orchestrator Preflight / Postflight Chain

```
KoreNet.API (ingress)
  └─ SovereignEnvelope middleware (validate + replay check)
       └─ KoreOrchestrator.Module
            ├─ Preflight:
            │    ├─ 1. KorePraetor  → authority/duress check + LICK-signed AuthEnvelope required
            │    ├─ 2. KoreAegis    → liquidity triage constraints
            │    ├─ 3. KoreNation   → entitlement check
            │    ├─ 4. Sentinel     → evidence gate (halt if missing)
            │    └─ 5. LICK         → sign execution decision
            │
            ├─ Execute:
            │    ├─ KoreVault / GBCC / KoreSettlement / PayLockX
            │    └─ KoreDiplomat (if inter-sovereign request)
            │
            └─ Postflight:
                 ├─ OmniView drift gate (fail closed on drift breach)
                 └─ KoreVeritas → emit VNO proof on finality
```

---

## Error Routing (Service Bus Topics)

| Category | Topic |
|---|---|
| Payment | `korenet-payment-errors` |
| Settlement | `korenet-settlement-errors` |
| Compliance | `korenet-compliance-errors` |
| Infrastructure / network | `korenet-infrastructure-errors` |
| Vault / auth / token | `korenet-vault-errors` |

All errors via `publishError` (Fleet Tools) before returning — enforced across FleetToolsClient.

---

## Canonical Doctrine (Bible)

> "Fail closed. Sign everything. Anchor everything. Settle before you post. Post before you pay. Pay before you publish."

- **Sentinel** has authority and obligation to HALT unless cryptographic evidence is present.
- **LICK** refuses to sign without an authorisation envelope.
- **OmniView** drift score is an authoritative consistency gate.
- **KoreNet.API** is the only authorised ingress for regulated instructions.
- **EventHub mirroring** is fail-open for the mirror only; financial gates remain fail-closed.
