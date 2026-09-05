# 08 — APPLICATION MATURITY MATRIX

587 deployable applications, grouped by primary family

**Generated:** 2026-09-05T22:02:58Z  
**Method:** brownfield assessment. Every statement below is traceable to a repository path or a measured value recorded in `Scripts/omega_gap_matrix/`.  
**Runtime verification:** not performed by this assessment. `deployable` means a deployment artifact exists, never that a service is running correctly.

---

## Definition

An **application** is a discovered component that carries a deployment artifact (Dockerfile,
Helm chart or Kubernetes manifest) and is not a test project. Machine-readable form:
`03_COMPLETE_APPLICATION_REGISTER.json`.

## How to read `Status`

| Status | Means |
|---|---|
| COMPLETE | source, tests, a deployment artifact and a CI reference all exist **in the repository**. It does **not** mean the service runs correctly. `runtimeVerified` is `false` for every component in this assessment. |
| PARTIAL | source exists; at least one of tests / deployment artifact / CI reference is missing. |
| DUPLICATE | the canonical component name resolves to more than one directory. |
| UNKNOWN | a build manifest or Dockerfile exists but there is no recognisable source. This population is where a stub-image factory hides. |
| TEST_ONLY | test project. |

## Estate totals

| Measure | Count | Share |
|---|---|---|
| Applications | 587 | 100% |
| With tests | 147 | 25% |
| Referenced in CI | 400 | 68% |
| With README | 82 | 14% |
| Status UNKNOWN | 49 | 8% |

187 deployable applications are not referenced by any CI workflow. Those can drift from
their built artifact without anything detecting it — the mechanism behind the stale-tag and
stub-image incidents recorded in this repository.

## By family

### F01 — KORE NATION CORE (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNation.Genesis.Module | `KoreNation.Genesis.Module` | csharp | 11 | - | Y | - | - | - | - | PARTIAL |
| KoreNation.Module | `KoreNation.Module` | csharp | 7 | - | Y | Y | Y | Y | - | PARTIAL |
| mcp-korenation-server | `Tools/mcp-korenation-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F02 — KORENET (164 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| _publish_msteams_ctx | `_publish_msteams_ctx` | none | 0 | - | Y | - | - | - | - | UNKNOWN |
| _publish_msteams_tmp | `_publish_msteams_tmp` | none | 0 | - | Y | - | - | - | - | UNKNOWN |
| afri-commodity-nexus | `charts/afri-commodity-nexus` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| afri-token | `charts/afri-token` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| african-ai-engine | `services/african-ai-engine` | python | 3 | - | Y | Y | Y | Y | - | PARTIAL |
| apex-elite-console | `services/apex-elite-console` | python | 3 | - | Y | - | - | - | - | PARTIAL |
| apps | `apps` | typescript | 96 | - | - | Y | Y | Y | Y | PARTIAL |
| benjii-orchestrator | `apps/benjii-orchestrator` | typescript | 54 | - | - | - | Y | - | Y | PARTIAL |
| benjii-prime | `services/benjii-prime` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| BitcoinService.Module | `BitcoinService.Module` | javascript | 24 | - | Y | Y | - | Y | Y | PARTIAL |
| bullion-backed-carbon | `charts/bullion-backed-carbon` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| carbon-credits | `charts/carbon-credits` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| CardCorrespondence.Module | `CardCorrespondence.Module` | csharp | 8 | - | Y | Y | Y | Y | - | PARTIAL |
| CardProcessor.Module | `CardProcessor.Module` | csharp | 5 | - | Y | Y | - | Y | - | PARTIAL |
| charts | `charts` | python | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| chat-gateway | `services/chat-gateway` | python | 33 | Y | Y | - | Y | Y | Y | COMPLETE |
| cmd | `cmd` | go | 1 | - | Y | - | - | - | - | PARTIAL |
| Common.Eventing | `src/Common.Eventing` | csharp | 9 | - | Y | - | - | - | - | PARTIAL |
| community-projects-tax | `charts/community-projects-tax` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| controlcenter | `charts/controlcenter` | none | 0 | - | Y | Y | Y | Y | - | UNKNOWN |
| core | `core` | python | 15 | - | Y | Y | Y | Y | - | DUPLICATE |
| core | `src/core` | solidity | 3 | - | - | Y | Y | Y | - | DUPLICATE |
| CorridorManagement.Module | `CorridorManagement.Module` | csharp | 7 | - | Y | - | - | - | - | PARTIAL |
| cryptohost-service | `charts/cryptohost-service` | none | 0 | - | Y | Y | Y | Y | - | UNKNOWN |
| CryptoHostService.Module | `CryptoHostService.Module` | javascript | 31 | Y | Y | Y | Y | Y | Y | COMPLETE |
| deploy | `deploy` | python | 20 | - | Y | Y | Y | Y | Y | PARTIAL |
| deploy-job | `charts/deploy-job` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| deploy_packages | `deploy_packages` | none | 0 | - | - | Y | Y | - | Y | UNKNOWN |
| diamond-certification | `charts/diamond-certification` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| docs | `docs` | sql | 71 | Y | - | Y | Y | Y | Y | COMPLETE |
| Documentation | `Documentation` | python | 3 | Y | - | Y | Y | Y | Y | COMPLETE |
| ecostress-lab | `services/ecostress-lab` | python | 3 | - | Y | - | - | Y | - | PARTIAL |
| EdgeNode.Service | `EdgeNode.Service` | csharp | 17 | Y | Y | Y | - | Y | - | COMPLETE |
| email-service | `email-service` | python | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| energy-credits | `charts/energy-credits` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| ESSL | `ESSL` | python | 73 | Y | Y | Y | Y | - | Y | PARTIAL |
| EternalDragon.Module | `EternalDragon.Module` | csharp | 10 | - | Y | Y | - | - | - | PARTIAL |
| EternalGateway.Module | `EternalGateway.Module` | csharp | 11 | Y | Y | - | - | Y | - | COMPLETE |
| ethereum-node | `charts/ethereum-node` | none | 0 | - | Y | Y | Y | Y | - | UNKNOWN |
| Extensions.Module | `Extensions.Module` | csharp | 3 | - | Y | Y | Y | Y | - | PARTIAL |
| external_integrations | `services/external_integrations` | python | 21 | - | Y | - | Y | Y | Y | PARTIAL |
| fnb-edge | `services/fnb-edge` | python | 6 | Y | Y | - | Y | Y | Y | COMPLETE |
| form-43-101 | `charts/form-43-101` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| frontend | `frontend` | typescript | 42 | Y | Y | Y | Y | Y | - | COMPLETE |
| fux-token | `charts/fux-token` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| FX.Module | `FX.Module` | csharp | 13 | - | Y | Y | - | Y | - | PARTIAL |
| GeneralBenjii.Allocation.Module | `GeneralBenjii.Allocation.Module` | csharp | 4 | - | Y | - | - | - | - | PARTIAL |
| GeneralBenjii.CommandCenter.Module | `GeneralBenjii.CommandCenter.Module` | csharp | 4 | - | Y | - | - | - | - | PARTIAL |
| gfv-tokens | `charts/gfv-tokens` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| gold-tourism | `charts/gold-tourism` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| helm | `helm` | none | 0 | - | - | Y | Y | Y | - | UNKNOWN |
| help-token | `charts/help-token` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| Hummingbird.Module | `Hummingbird.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| infra | `infra` | javascript | 13 | - | Y | Y | Y | Y | Y | PARTIAL |
| Infrastructure | `Infrastructure` | python | 40 | Y | Y | Y | Y | Y | Y | DUPLICATE |
| infrastructure | `src/infrastructure` | typescript | 3 | - | - | Y | Y | Y | - | DUPLICATE |
| Integrations.Module | `Integrations.Module` | csharp | 3 | - | Y | Y | Y | Y | - | PARTIAL |
| internal | `internal` | go | 5 | Y | - | Y | Y | Y | - | COMPLETE |
| investec-pb | `services/investec-pb` | python | 7 | Y | Y | - | Y | Y | Y | COMPLETE |
| inward-collector | `services/inward-collector` | python | 9 | Y | Y | - | Y | - | Y | PARTIAL |
| inward-confirmation-ingestor | `services/inward-confirmation-ingestor` | python | 21 | Y | Y | - | Y | - | - | PARTIAL |
| iot-rfid-tracking | `charts/iot-rfid-tracking` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| KCM1_LAUNCH | `KCM1_LAUNCH` | javascript | 8 | Y | Y | Y | Y | - | - | PARTIAL |
| KMA.Module | `KMA.Module` | csharp | 21 | Y | Y | - | - | Y | - | COMPLETE |
| korebilling | `services/korebilling` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| korecard-issuing | `services/korecard-issuing` | python | 9 | Y | Y | - | - | - | - | PARTIAL |
| KoreCard.Module | `KoreCard.Module` | csharp | 26 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreCardGateway.Module | `KoreCardGateway.Module` | csharp | 18 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreCardOrchestrator.Module | `KoreCardOrchestrator.Module` | csharp | 24 | - | Y | Y | - | Y | - | PARTIAL |
| korecert | `services/korecert` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| korecollect | `services/korecollect` | python | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreConsensus.Rootmetric | `KoreConsensus.Rootmetric` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| KoreCRM.Module | `KoreCRM.Module` | csharp | 9 | - | Y | Y | - | - | - | PARTIAL |
| korecustody | `services/korecustody` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| KoreEcoSystem | `KoreEcoSystem` | csharp | 421 | Y | Y | Y | Y | Y | Y | COMPLETE |
| korefees | `services/korefees` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| koregl | `services/koregl` | python | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreGlobal.Module | `KoreGlobal.Module` | csharp | 9 | - | Y | Y | Y | Y | - | PARTIAL |
| koreinsure | `services/koreinsure` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| korelend-platform | `services/korelend-platform` | python | 9 | Y | Y | - | - | - | - | PARTIAL |
| korelimit | `services/korelimit` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| KoreNet | `src/KoreNet` | csharp | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| korenet-migrations | `charts/korenet-migrations` | none | 0 | - | - | Y | - | - | - | UNKNOWN |
| korenet-omega777 | `korenet-omega777` | python | 66 | Y | Y | - | Y | - | Y | PARTIAL |
| korenet-prime | `services/korenet-prime` | python | 32 | Y | Y | - | Y | Y | Y | COMPLETE |
| korenet-umbrella | `charts/korenet-umbrella` | none | 0 | - | - | Y | Y | Y | - | UNKNOWN |
| KoreNet.AccountsOrchestrator.Module | `KoreNet.AccountsOrchestrator.Module` | csharp | 71 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.Activation | `src/KoreNet.Activation` | csharp | 9 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.API | `KoreNet.API` | csharp | 1249 | Y | Y | Y | Y | Y | Y | DUPLICATE |
| KoreNet.Api.Client | `src/KoreNet.Api.Client` | csharp | 19 | - | Y | Y | - | Y | - | PARTIAL |
| KoreNet.Blockchain | `KoreNet.Blockchain` | javascript | 116 | Y | Y | - | Y | Y | - | COMPLETE |
| KoreNet.Config | `KoreNet.Config` | csharp | 7 | - | - | Y | Y | - | - | DUPLICATE |
| KoreNet.Config | `src/KoreNet.Config` | csharp | 7 | - | - | Y | Y | - | - | DUPLICATE |
| KoreNet.Data | `KoreNet.Data` | csharp | 5 | - | Y | Y | Y | Y | - | DUPLICATE |
| KoreNet.Data | `src/KoreNet.Data` | csharp | 30 | - | - | Y | Y | Y | - | DUPLICATE |
| KoreNet.ForensicPack | `src/KoreNet.ForensicPack` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.Forensics | `src/KoreNet.Forensics` | csharp | 7 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.Platform | `KoreNet.Platform` | csharp | 28 | Y | - | - | Y | Y | Y | COMPLETE |
| KoreNet.Platform.Host | `KoreNet.Platform.Host` | csharp | 1 | - | Y | - | - | - | - | PARTIAL |
| KoreNet.Posting | `src/KoreNet.Posting` | csharp | 8 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.StripeWebhook | `KoreNet.StripeWebhook` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.Teams | `KoreNet.Teams` | csharp | 15 | Y | - | - | Y | Y | - | COMPLETE |
| KoreNet.Topology | `KoreNet.Topology` | csharp | 5 | - | - | Y | Y | - | - | PARTIAL |
| korenet_autonomous_final (1) | `korenet_autonomous_final (1)` | python | 2 | Y | Y | - | Y | - | - | PARTIAL |
| korenet_infrastructure | `korenet_infrastructure` | python | 5731 | Y | Y | Y | Y | Y | Y | COMPLETE |
| korepipeline | `services/korepipeline` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| KorePraetor.Module | `KorePraetor.Module` | csharp | 7 | Y | Y | Y | Y | - | - | PARTIAL |
| korepricing | `services/korepricing` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| korerecon | `services/korerecon` | python | 8 | Y | Y | Y | - | Y | - | COMPLETE |
| korerecon-ops | `services/korerecon-ops` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| korereg | `services/korereg` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| KoreS2SIBAN.Module | `KoreS2SIBAN.Module` | csharp | 9 | - | Y | Y | - | Y | - | PARTIAL |
| koresettle | `services/koresettle` | python | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| koreshadow | `services/koreshadow` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| KoreSshDelivery.Module | `KoreSshDelivery.Module` | csharp | 6 | - | Y | Y | - | Y | - | PARTIAL |
| koretax | `services/koretax` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| KoreTunnel.Module | `KoreTunnel.Module` | csharp | 7 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreVirtualCardManager.Module | `KoreVirtualCardManager.Module` | csharp | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| livinci-orchestrator | `services/livinci-orchestrator` | python | 1 | - | Y | - | Y | - | - | PARTIAL |
| migration-runner | `charts/migration-runner` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| MLG.AnomalyHunt.Module | `MLG.AnomalyHunt.Module` | csharp | 40 | Y | Y | - | - | - | Y | PARTIAL |
| modules | `src/modules` | csharp | 472 | Y | Y | Y | Y | Y | - | COMPLETE |
| MSTeamsNotification.Module | `MSTeamsNotification.Module` | csharp | 34 | Y | Y | Y | - | Y | Y | COMPLETE |
| NCD_Issuance_Orchestrator_Pack | `NCD_Issuance_Orchestrator_Pack` | python | 6 | - | - | - | Y | - | Y | PARTIAL |
| NetworkTokenService.Module | `NetworkTokenService.Module` | csharp | 2 | - | Y | - | - | - | - | PARTIAL |
| nomfc-community | `charts/nomfc-community` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| nostro-operations | `nostro-operations` | python | 3 | - | Y | - | Y | Y | Y | PARTIAL |
| omega10 | `services/omega10` | python | 172 | Y | Y | - | Y | Y | Y | COMPLETE |
| omega20 | `services/omega20` | python | 314 | Y | Y | - | Y | Y | - | COMPLETE |
| omega30 | `services/omega30` | python | 153 | Y | Y | - | Y | Y | - | COMPLETE |
| omega40 | `services/omega40` | python | 45 | Y | Y | - | Y | Y | - | COMPLETE |
| One.KoreNet.Module | `One.KoreNet.Module` | csharp | 7 | - | Y | Y | Y | Y | - | PARTIAL |
| Operations | `Operations` | sql | 5 | - | - | Y | Y | Y | Y | PARTIAL |
| ops | `ops` | python | 17 | Y | Y | - | Y | - | Y | PARTIAL |
| orchestration-service | `orchestration-service` | python | 3 | - | Y | Y | - | Y | - | PARTIAL |
| patch | `patch` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| physical-storage-network | `charts/physical-storage-network` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| Scripts | `Scripts` | python | 834 | Y | - | Y | Y | Y | Y | COMPLETE |
| search-events | `services/search-events` | python | 8 | Y | Y | - | Y | Y | Y | COMPLETE |
| services | `services` | python | 1626 | Y | Y | Y | Y | Y | Y | DUPLICATE |
| services | `src/services` | typescript | 7 | - | Y | Y | Y | Y | - | DUPLICATE |
| shadow-balancing | `charts/shadow-balancing` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| shared | `services/shared` | python | 90 | Y | - | Y | Y | Y | - | COMPLETE |
| skr-issuance | `charts/skr-issuance` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| spot-commodity-exchange | `charts/spot-commodity-exchange` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| src | `src` | csharp | 854 | Y | Y | - | - | - | Y | PARTIAL |
| stablecoin-module | `charts/stablecoin-module` | none | 0 | - | Y | - | - | - | - | DUPLICATE |
| Stablecoin.Module | `Stablecoin.Module` | csharp | 6 | - | Y | Y | Y | Y | - | DUPLICATE |
| stripe-webhook-injector | `services/stripe-webhook-injector` | none | 0 | - | Y | Y | Y | Y | - | UNKNOWN |
| Supersonic.Module | `Supersonic.Module` | csharp | 4 | - | - | Y | Y | Y | - | PARTIAL |
| sustainable-gold | `charts/sustainable-gold` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| symbolic | `symbolic` | python | 38 | - | - | Y | Y | Y | - | PARTIAL |
| teams-inbound-responder | `services/teams-inbound-responder` | typescript | 4 | Y | Y | - | Y | - | - | PARTIAL |
| Teams.Integration.Module | `Teams.Integration.Module` | csharp | 4 | - | Y | - | - | Y | - | PARTIAL |
| tenant-platform | `services/tenant-platform` | python | 5 | Y | Y | - | Y | - | - | PARTIAL |
| tier-one-trading | `services/tier-one-trading` | python | 16 | Y | Y | - | Y | Y | - | COMPLETE |
| UAL.Module | `UAL.Module` | csharp | 4 | - | Y | - | - | Y | - | PARTIAL |
| UFG.Module | `UFG.Module` | csharp | 6 | - | Y | - | - | Y | - | PARTIAL |
| ULL.Module | `ULL.Module` | csharp | 7 | - | Y | Y | - | Y | - | PARTIAL |
| UMA.Module | `UMA.Module` | csharp | 14 | - | Y | - | - | Y | - | PARTIAL |
| umbrella-services | `umbrella-services` | none | 0 | - | Y | - | - | Y | - | UNKNOWN |
| vale | `charts/vale` | none | 0 | - | Y | Y | Y | Y | - | UNKNOWN |
| Validation.Module | `Validation.Module` | csharp | 3 | - | Y | Y | Y | Y | - | PARTIAL |
| WCF-Integration | `WCF-Integration` | csharp | 19 | - | Y | - | Y | - | Y | PARTIAL |

### F03 — KORECHAIN (9 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| BlockchainMonitor.Module | `BlockchainMonitor.Module` | csharp | 16 | - | Y | Y | Y | Y | Y | PARTIAL |
| ChainDeployment.Module | `ChainDeployment.Module` | csharp | 4 | - | Y | Y | - | - | - | PARTIAL |
| korechain-api | `charts/korechain-api` | python | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| korechain-listener | `charts/korechain-listener` | python | 1 | - | Y | Y | - | Y | - | PARTIAL |
| korechain-settlement | `services/korechain-settlement` | python | 6 | Y | Y | - | - | - | - | PARTIAL |
| KoreChain.Module | `KoreChain.Module` | csharp | 3 | - | - | Y | Y | Y | - | PARTIAL |
| KoreChain.Orchestration.Module | `KoreChain.Orchestration.Module` | csharp | 4 | - | Y | - | - | - | - | PARTIAL |
| KoreChain.Validators | `KoreChain.Validators` | csharp | 126 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-blockchainmonitor-server | `Tools/mcp-blockchainmonitor-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F04 — KOREID (7 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koreid-bank-settlement-control | `apps/koreid-bank-settlement-control` | typescript | 24 | - | - | - | Y | - | Y | PARTIAL |
| koreid-module | `charts/koreid-module` | none | 0 | - | Y | - | - | - | - | DUPLICATE |
| koreid-platform | `services/koreid-platform` | python | 10 | Y | Y | - | - | - | - | PARTIAL |
| koreid-portal | `koreid-portal` | typescript | 8 | - | Y | - | - | Y | - | PARTIAL |
| KoreID.Module | `KoreID.Module` | csharp | 13 | Y | Y | Y | Y | Y | - | DUPLICATE |
| KoreIdBankSettlement.Module | `KoreIdBankSettlement.Module` | csharp | 16 | - | Y | - | - | - | - | PARTIAL |
| mcp-koreid-server | `Tools/mcp-koreid-server` | typescript | 1 | - | Y | - | - | - | - | PARTIAL |

### F05 — KOREVAULT (9 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| CardTokenVault.Module | `CardTokenVault.Module` | csharp | 5 | - | Y | Y | - | Y | - | PARTIAL |
| korevault | `src/korevault` | python | 1 | - | - | Y | Y | Y | - | PARTIAL |
| korevault-ledger | `charts/korevault-ledger` | python | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreVault.CreditReconciliation | `KoreVault.CreditReconciliation` | csharp | 34 | - | Y | - | Y | Y | Y | PARTIAL |
| KoreVault.Master | `KoreVault.Master` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreVault.Module | `KoreVault.Module` | csharp | 8 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreVaultDAO.Module | `KoreVaultDAO.Module` | csharp | 10 | Y | Y | Y | - | Y | - | COMPLETE |
| mcp-korevaults-server | `Tools/mcp-korevaults-server` | typescript | 4 | Y | Y | - | Y | Y | - | COMPLETE |
| vault-dashboard | `services/vault-dashboard` | python | 6 | - | Y | - | - | Y | - | PARTIAL |

### F06 — KOREROUTER (7 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korerouter-module | `charts/korerouter-module` | none | 0 | - | Y | - | - | - | - | DUPLICATE |
| KoreRouter.Module | `KoreRouter.Module` | csharp | 11 | - | Y | Y | Y | Y | - | DUPLICATE |
| mcp-korerouter-server | `Tools/mcp-korerouter-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-railsync-server | `Tools/mcp-railsync-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| MessagingRail.Adapters.Module | `MessagingRail.Adapters.Module` | csharp | 15 | - | Y | - | - | - | - | PARTIAL |
| Rails.Module | `Rails.Module` | csharp | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| RailSync.Module | `RailSync.Module` | csharp | 32 | Y | - | Y | Y | - | - | PARTIAL |

### F07 — KOREORACLE (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koreoracle-module | `charts/koreoracle-module` | none | 0 | - | Y | - | - | - | - | DUPLICATE |
| KoreOracle.Module | `KoreOracle.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | DUPLICATE |
| mcp-koreoracle-server | `Tools/mcp-koreoracle-server` | typescript | 3 | Y | Y | - | - | Y | Y | COMPLETE |

### F08 — KOREPULSE (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korepulse-module | `charts/korepulse-module` | none | 0 | - | Y | - | - | - | - | DUPLICATE |
| KorePulse.Module | `KorePulse.Module` | csharp | 12 | - | Y | Y | Y | Y | - | DUPLICATE |

### F09 — KOREVALUES (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korevalues-module | `charts/korevalues-module` | none | 0 | - | Y | - | - | - | - | DUPLICATE |
| KoreValues.Module | `KoreValues.Module` | csharp | 8 | - | Y | Y | Y | Y | - | DUPLICATE |

### F10 — KOREPAY (7 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korepay | `services/korepay` | python | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| KorePay.Module | `KorePay.Module` | csharp | 8 | - | Y | Y | Y | Y | - | PARTIAL |
| KorePaymentMirror.Module | `KorePaymentMirror.Module` | csharp | 23 | Y | Y | Y | - | - | - | PARTIAL |
| mcp-korepay-server | `Tools/mcp-korepay-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| PayBlockX.Module | `PayBlockX.Module` | csharp | 4 | - | Y | Y | Y | - | - | PARTIAL |
| PayLocksX.Module | `PayLocksX.Module` | csharp | 4 | - | Y | Y | - | - | - | PARTIAL |
| PayLockX | `PayLockX` | typescript | 8 | - | - | Y | Y | Y | - | PARTIAL |

### F11 — KOREAUTH (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| CredentialLifecycle.Host | `CredentialLifecycle.Host` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.Auth | `KoreNet.Auth` | csharp | 7 | - | - | - | Y | - | - | PARTIAL |
| QuantumHandshake.Module | `QuantumHandshake.Module` | csharp | 5 | - | Y | Y | Y | Y | - | PARTIAL |

### F12 — KOREGOVERNANCE (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| governance | `governance` | python | 9 | Y | - | Y | Y | Y | - | COMPLETE |
| governance-dashboard | `services/governance-dashboard` | python | 8 | Y | Y | Y | - | Y | - | COMPLETE |
| KoreNet.Governance | `KoreNet.Governance` | csharp | 24 | Y | - | Y | - | - | - | PARTIAL |
| mcp-governance-server | `Tools/mcp-governance-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F13 — KORECOMPLIANCE (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| compliance-dashboard | `services/compliance-dashboard` | python | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| event-compliance-monitor | `services/event-compliance-monitor` | python | 15 | Y | Y | - | Y | Y | Y | COMPLETE |
| mcp-compliance-mesh-server | `Tools/mcp-compliance-mesh-server` | typescript | 4 | Y | Y | - | Y | Y | - | COMPLETE |
| mcp-compliance-server | `Tools/mcp-compliance-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F14 — KORESTANDARDS (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Kore.ISO20022 | `src/Kore.ISO20022` | csharp | 8 | - | - | Y | Y | Y | - | PARTIAL |
| koreiso | `services/koreiso` | python | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreISO20022.Module | `KoreISO20022.Module` | csharp | 9 | - | Y | Y | Y | Y | Y | PARTIAL |

### F15 — KOREPOLICY (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ToggleManagement.Module | `ToggleManagement.Module` | csharp | 7 | - | Y | Y | - | - | - | PARTIAL |

### F18 — KOREORCHESTRATOR (7 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| CelestialQuantumOrchestrator.Module | `CelestialQuantumOrchestrator.Module` | csharp | 1 | - | Y | - | - | - | - | PARTIAL |
| DeploymentOrchestrator.Module | `DeploymentOrchestrator.Module` | csharp | 5 | - | Y | Y | - | - | - | PARTIAL |
| Enterprise.Orchestration.Module | `Enterprise.Orchestration.Module` | csharp | 8 | - | Y | Y | - | Y | - | PARTIAL |
| KoreOrch.Module | `KoreOrch.Module` | csharp | 9 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreOrchestrator.Module | `KoreOrchestrator.Module` | csharp | 108 | - | Y | Y | Y | Y | Y | PARTIAL |
| LIFE.Orchestrator | `LIFE.Orchestrator` | csharp | 6 | - | Y | Y | Y | - | - | PARTIAL |
| mcp-koreorchestrator-server | `Tools/mcp-koreorchestrator-server` | typescript | 1 | - | Y | - | - | - | - | PARTIAL |

### F19 — KOREAI (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AzureAIFoundry.Module | `AzureAIFoundry.Module` | csharp | 3 | - | Y | Y | Y | Y | - | PARTIAL |
| DevinAI.Integration.Module | `DevinAI.Integration.Module` | csharp | 8 | - | Y | Y | - | Y | - | PARTIAL |
| KoreAI.Integration.Module | `KoreAI.Integration.Module` | csharp | 11 | Y | Y | Y | - | Y | - | COMPLETE |
| NvidiaAIFoundry.Integration.Module | `NvidiaAIFoundry.Integration.Module` | csharp | 5 | - | Y | Y | - | Y | - | PARTIAL |

### F20 — SENTINEL (23 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNet.Sentinel | `src/KoreNet.Sentinel` | csharp | 11 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreNet.SentinelEnforce | `src/KoreNet.SentinelEnforce` | csharp | 1 | - | Y | - | Y | Y | - | PARTIAL |
| KoreSentinel.Module | `KoreSentinel.Module` | none | 0 | - | Y | - | - | Y | - | UNKNOWN |
| mcp-sentinel-monitor-server | `Tools/mcp-sentinel-monitor-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-sentinel-server | `Tools/mcp-sentinel-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| Sentinel | `Sentinel` | csharp | 313 | Y | Y | Y | Y | Y | Y | COMPLETE |
| sentinel-dashboard | `services/sentinel-dashboard` | python | 8 | Y | Y | Y | - | Y | - | COMPLETE |
| sentinel-krpt-api | `services/sentinel-krpt-api` | csharp | 14 | Y | Y | Y | - | Y | Y | COMPLETE |
| sentinel-omniview | `services/sentinel-omniview` | csharp | 26 | - | Y | Y | Y | Y | Y | PARTIAL |
| Sentinel.Core | `Sentinel.Core` | csharp | 85 | - | - | Y | - | Y | Y | PARTIAL |
| Sentinel.Escalation.Module | `Sentinel.Escalation.Module` | csharp | 33 | - | - | Y | - | Y | - | PARTIAL |
| Sentinel.ForceClear | `Sentinel.ForceClear` | csharp | 14 | Y | - | Y | Y | Y | Y | COMPLETE |
| Sentinel.ForceClear.Engine | `Sentinel.ForceClear.Engine` | csharp | 2 | - | Y | Y | Y | Y | - | PARTIAL |
| Sentinel.ForceClear.Service | `Sentinel.ForceClear.Service` | csharp | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| Sentinel.Inbound.Worker | `Sentinel.Inbound.Worker` | csharp | 4 | - | Y | Y | - | Y | - | PARTIAL |
| Sentinel.LedgerFinality | `Sentinel.LedgerFinality` | csharp | 40 | Y | Y | - | - | Y | - | COMPLETE |
| Sentinel.Module | `Sentinel.Module` | csharp | 57 | Y | Y | Y | Y | Y | Y | COMPLETE |
| Sentinel.Persona.Module | `Sentinel.Persona.Module` | csharp | 7 | - | Y | - | Y | Y | - | PARTIAL |
| SentinelCLI | `SentinelCLI` | go | 13 | - | Y | Y | Y | Y | - | PARTIAL |
| SentinelLiveMonitor.Module | `SentinelLiveMonitor.Module` | csharp | 1 | - | Y | Y | - | Y | - | PARTIAL |
| SentinelMobileApp | `SentinelMobileApp` | csharp | 41 | - | - | Y | - | Y | - | PARTIAL |
| SentinelWebApi | `SentinelWebApi` | csharp | 48 | - | Y | - | - | Y | Y | PARTIAL |
| SentinelWebApp | `SentinelWebApp` | csharp | 32 | - | Y | - | - | Y | - | PARTIAL |

### F23 — IFICH (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| IFICH.Module | `IFICH.Module` | csharp | 18 | - | Y | Y | Y | - | - | PARTIAL |

### F24 — AFRA (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AFRA.Module | `AFRA.Module` | csharp | 9 | - | Y | Y | Y | Y | - | PARTIAL |

### F25 — ACB (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ACB.Module | `ACB.Module` | csharp | 6 | - | Y | - | Y | - | - | PARTIAL |

### F26 — S.A.T.O.S.H.I. (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| EmperorSatoshi.Module | `EmperorSatoshi.Module` | csharp | 2 | - | Y | Y | - | - | - | PARTIAL |

### F27 — GRU (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| GRU.Module | `GRU.Module` | csharp | 6 | - | Y | - | Y | - | - | PARTIAL |

### F31 — UBI (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| UBI.Module | `UBI.Module` | csharp | 5 | - | Y | - | Y | - | - | PARTIAL |

### F32 — MEDICAL (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Healthcare.Module | `Healthcare.Module` | csharp | 5 | - | Y | Y | Y | - | - | PARTIAL |

### F33 — EDUCATION (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Education.Module | `Education.Module` | csharp | 5 | - | Y | Y | Y | - | - | PARTIAL |
| koreacademy | `services/koreacademy` | python | 23 | - | Y | - | - | Y | Y | PARTIAL |

### F34 — PASSPORT (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KorePassport.Module | `KorePassport.Module` | csharp | 9 | - | Y | Y | Y | Y | - | PARTIAL |

### F35 — DIPLOMATIC (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreDiplomat.Module | `KoreDiplomat.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |

### F36 — TREATY (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Treaty.Module | `Treaty.Module` | csharp | 5 | - | Y | Y | Y | Y | - | PARTIAL |

### F37 — DEBT (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| green-bonds | `charts/green-bonds` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |

### F38 — TREASURY (11 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korefx-treasury | `services/korefx-treasury` | python | 8 | Y | Y | - | - | - | - | PARTIAL |
| KoreNet.TreasuryAssert | `src/KoreNet.TreasuryAssert` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| koretreasury | `services/koretreasury` | python | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| koretreasury-foundation | `services/koretreasury-foundation` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| mcp-treasury-efficiency-intelligence-server | `Tools/mcp-treasury-efficiency-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-treasury-ops-server | `Tools/mcp-treasury-ops-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| mcp-treasury-os-server | `Tools/mcp-treasury-os-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| treasury-assert | `services/treasury-assert` | python | 1 | - | Y | Y | - | Y | - | PARTIAL |
| treasury-dashboard | `services/treasury-dashboard` | python | 8 | - | Y | Y | Y | Y | - | PARTIAL |
| treasury-dashboard-build | `treasury-dashboard-build` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| Treasury.Module | `Treasury.Module` | csharp | 10 | - | Y | Y | Y | Y | - | PARTIAL |

### F39 — MONETARY LAYER (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| M1TokenDeployment.Module | `M1TokenDeployment.Module` | csharp | 5 | - | Y | Y | Y | - | - | PARTIAL |
| MoneySupply.Module | `MoneySupply.Module` | csharp | 8 | - | Y | Y | Y | - | - | PARTIAL |

### F41 — TOKENIZATION (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Tokenization.Module | `Tokenization.Module` | csharp | 5 | - | Y | Y | Y | Y | - | PARTIAL |

### F42 — MINTING (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| FlashMint.Module | `FlashMint.Module` | csharp | 4 | - | Y | Y | Y | Y | - | PARTIAL |

### F44 — LIQUIDITY (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ExchangeLiquidity.Module | `ExchangeLiquidity.Module` | csharp | 7 | - | Y | Y | Y | - | - | PARTIAL |
| FlashLoan.Module | `FlashLoan.Module` | csharp | 4 | - | - | Y | Y | Y | - | PARTIAL |
| koreliquidity-intel | `services/koreliquidity-intel` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| Liquidity.Oracle | `src/Liquidity.Oracle` | csharp | 5 | - | Y | Y | - | - | - | PARTIAL |
| Liquidity.Reservations | `src/Liquidity.Reservations` | csharp | 3 | - | Y | - | - | - | - | PARTIAL |
| LiquidityCard.Module | `LiquidityCard.Module` | csharp | 5 | - | Y | Y | Y | Y | - | PARTIAL |
| mcp-flashloan-server | `Tools/mcp-flashloan-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-liquidity-intelligence-server | `Tools/mcp-liquidity-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |

### F46 — PUBLIC MARKETS (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreExchange.Module | `KoreExchange.Module` | csharp | 5 | - | Y | Y | Y | Y | - | PARTIAL |

### F47 — TRADING PAIRS (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koretradex-platform | `services/koretradex-platform` | python | 13 | Y | Y | - | Y | Y | - | COMPLETE |
| KoreTradeX.Module | `KoreTradeX.Module` | csharp | 13 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-koretradex-server | `Tools/mcp-koretradex-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F48 — SWAPPING (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AtomicSwap.Module | `AtomicSwap.Module` | csharp | 6 | - | Y | Y | Y | Y | - | PARTIAL |

### F51 — CROSS-CHAIN BRIDGES (11 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| bridge-bsc-polygon | `charts/bridge-bsc-polygon` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| bridge-eth-btc | `charts/bridge-eth-btc` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| bridge-tron-eth | `charts/bridge-tron-eth` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| BridgeDeployment.Module | `BridgeDeployment.Module` | csharp | 4 | - | Y | - | - | - | - | PARTIAL |
| korebridge-federation-signer | `Tools/korebridge-federation-signer` | python | 6 | Y | Y | - | Y | - | Y | PARTIAL |
| korebridge-relayer | `Tools/korebridge-relayer` | python | 9 | Y | Y | - | Y | - | Y | PARTIAL |
| KoreBridge.Module | `KoreBridge.Module` | csharp | 29 | Y | Y | Y | Y | Y | Y | COMPLETE |
| mcp-korebridge-server | `Tools/mcp-korebridge-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| sovereignbridge | `services/sovereignbridge` | python | 1 | - | Y | Y | - | - | - | PARTIAL |
| UniversalBridges.Module | `UniversalBridges.Module` | csharp | 6 | Y | - | Y | Y | Y | - | COMPLETE |
| UniversalBridges.Service | `UniversalBridges.Service` | csharp | 1 | - | Y | Y | Y | Y | - | PARTIAL |

### F52 — BLOCK07 (6 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Block07.Module | `Block07.Module` | csharp | 10 | - | Y | Y | Y | - | - | PARTIAL |
| Genesis.Reconcile.Service | `Genesis.Reconcile.Service` | csharp | 1 | - | Y | Y | - | Y | - | PARTIAL |
| GenesisBlock07.Module | `GenesisBlock07.Module` | csharp | 5 | - | Y | Y | Y | - | - | PARTIAL |
| KoreNet.Genesis | `src/KoreNet.Genesis` | csharp | 7 | - | - | - | Y | - | - | PARTIAL |
| KoreNet.JPM.Genesis.Module | `KoreNet.JPM.Genesis.Module` | csharp | 22 | - | Y | - | - | Y | - | PARTIAL |
| mcp-genesis-server | `Tools/mcp-genesis-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |

### F55 — LEDGER SYNCHRONIZATION (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| balkc-ledger | `charts/balkc-ledger` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| Fabric.LedgerApi | `Fabric.LedgerApi` | csharp | 7 | Y | Y | - | - | Y | - | COMPLETE |
| korebank-ledger | `services/korebank-ledger` | python | 7 | Y | Y | - | - | - | - | PARTIAL |
| KoreLedger.Module | `KoreLedger.Module` | csharp | 7 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreNet.Ledger.Core | `KoreNet.Ledger.Core` | csharp | 47 | Y | Y | - | - | Y | - | COMPLETE |
| KoreNet.LedgerTruth | `src/KoreNet.LedgerTruth` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| ledger-dashboard | `services/ledger-dashboard` | python | 7 | Y | Y | Y | - | Y | - | COMPLETE |
| mcp-ledger-server | `Tools/mcp-ledger-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F58 — UV VERIFICATION (5 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNet.Verification | `src/KoreNet.Verification` | csharp | 9 | - | - | - | Y | Y | - | PARTIAL |
| mcp-verification-server | `Tools/mcp-verification-server` | typescript | 2 | - | Y | - | Y | - | - | PARTIAL |
| satellite-verification | `charts/satellite-verification` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| verification-portal | `services/verification-portal` | python | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| Verify.Service | `Verify.Service` | javascript | 1 | - | Y | Y | Y | Y | - | PARTIAL |

### F59 — BANK INTEGRATION (16 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| bank-dashboard | `services/bank-dashboard` | python | 7 | - | Y | Y | - | Y | - | PARTIAL |
| banking | `banking` | python | 5 | - | - | Y | Y | Y | - | PARTIAL |
| banking-portal | `services/banking-portal` | python | 24 | Y | Y | Y | Y | Y | - | COMPLETE |
| Banking.Module | `Banking.Module` | csharp | 8 | - | Y | Y | Y | Y | - | PARTIAL |
| BankOnboarding.Module | `BankOnboarding.Module` | csharp | 2 | - | Y | - | - | - | - | PARTIAL |
| Banks.Module | `Banks.Module` | csharp | 7 | - | Y | Y | Y | Y | - | PARTIAL |
| elite-bank | `services/elite-bank` | python | 3 | - | Y | Y | - | Y | - | PARTIAL |
| GBCC.PerBankAutomation.Module | `GBCC.PerBankAutomation.Module` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| InternationalReceptors.Module | `InternationalReceptors.Module` | csharp | 10 | - | Y | - | - | Y | - | PARTIAL |
| JPM.Module | `JPM.Module` | csharp | 9 | - | Y | - | - | Y | - | PARTIAL |
| JPMPrimevalSource.Module | `JPMPrimevalSource.Module` | csharp | 16 | - | Y | - | - | Y | - | PARTIAL |
| korenet-bank-overlay | `charts/korenet-bank-overlay` | none | 0 | - | - | Y | - | - | - | UNKNOWN |
| KoreNet.JPM.Totality | `KoreNet.JPM.Totality` | csharp | 56 | Y | Y | Y | - | Y | Y | COMPLETE |
| mcp-bank-server | `Tools/mcp-bank-server` | typescript | 3 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-corebanking-server | `Tools/mcp-corebanking-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| morrisonbank | `services/morrisonbank` | python | 5 | - | Y | - | - | Y | Y | PARTIAL |

### F60 — PAYMENT RAILS (12 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| FastPass.Module | `FastPass.Module` | csharp | 6 | - | Y | Y | Y | - | - | PARTIAL |
| KoreNet.SAPaymentVisibility.Module | `KoreNet.SAPaymentVisibility.Module` | csharp | 23 | - | Y | - | - | Y | - | PARTIAL |
| KoreSwiftNet.Module | `KoreSwiftNet.Module` | csharp | 15 | Y | Y | Y | - | Y | - | COMPLETE |
| mcp-payments-server | `Tools/mcp-payments-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| OnOffRamp.Module | `OnOffRamp.Module` | csharp | 7 | - | Y | Y | - | Y | - | PARTIAL |
| payment-confirmation-reconciler | `services/payment-confirmation-reconciler` | python | 28 | Y | Y | - | - | Y | - | COMPLETE |
| payment-processor | `charts/payment-processor` | none | 0 | - | - | Y | - | - | - | UNKNOWN |
| PaymentDiagnostics.Module | `PaymentDiagnostics.Module` | csharp | 3 | - | Y | Y | - | - | - | PARTIAL |
| PaymentFinality.Module | `PaymentFinality.Module` | csharp | 41 | - | - | Y | - | - | - | PARTIAL |
| PaymentReconciliation.Module | `PaymentReconciliation.Module` | python | 25 | Y | Y | Y | Y | Y | Y | COMPLETE |
| RTGSConnector.Module | `RTGSConnector.Module` | csharp | 11 | Y | Y | Y | - | Y | - | COMPLETE |
| SwiftGateway.Module | `SwiftGateway.Module` | csharp | 1 | - | Y | Y | Y | Y | - | PARTIAL |

### F62 — SWIFT CONNECTIVITY (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| swift-dashboard | `services/swift-dashboard` | python | 4 | - | Y | - | Y | Y | - | PARTIAL |

### F63 — CLEARING (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| SettlementClearing.Module | `SettlementClearing.Module` | csharp | 7 | - | Y | - | - | - | - | PARTIAL |

### F64 — SETTLEMENT (14 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AtomicSettlement.Module | `AtomicSettlement.Module` | csharp | 5 | - | Y | Y | - | - | - | PARTIAL |
| escrow-contracts | `charts/escrow-contracts` | none | 0 | - | - | Y | - | - | - | UNKNOWN |
| escrow-webhook | `services/escrow-webhook` | python | 3 | - | Y | - | - | Y | - | PARTIAL |
| Escrow.Module | `Escrow.Module` | csharp | 24 | Y | Y | Y | Y | Y | - | COMPLETE |
| ITT-Transmission-Settlement-Escrow | `ITT-Transmission-Settlement-Escrow` | python | 9 | - | - | Y | - | - | Y | PARTIAL |
| KoreSettlement.Module | `KoreSettlement.Module` | csharp | 16 | - | Y | Y | Y | Y | - | PARTIAL |
| mcp-atomic-settlement-server | `Tools/mcp-atomic-settlement-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-escrow-smart-contracts-server | `Tools/mcp-escrow-smart-contracts-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-settlement-intelligence-server | `Tools/mcp-settlement-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-settlement-risk-intelligence-server | `Tools/mcp-settlement-risk-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-settlement-server | `Tools/mcp-settlement-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| Settlement.RoutePlanner | `src/Settlement.RoutePlanner` | csharp | 7 | - | Y | - | - | - | - | PARTIAL |
| Settlement.StateMachine | `src/Settlement.StateMachine` | csharp | 6 | - | Y | - | - | - | - | PARTIAL |
| settlements-dashboard | `services/settlements-dashboard` | python | 6 | - | Y | Y | Y | Y | - | PARTIAL |

### F65 — RECONCILIATION (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreReconcile.Services | `KoreReconcile.Services` | csharp | 9 | - | Y | - | - | Y | - | PARTIAL |
| mcp-reconciliation-server | `Tools/mcp-reconciliation-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| reconciliation-cron | `charts/reconciliation-cron` | python | 1 | - | Y | Y | - | Y | - | PARTIAL |
| Reconciliation.Engine | `src/Reconciliation.Engine` | csharp | 6 | - | Y | - | - | - | - | PARTIAL |

### F67 — COLLATERAL (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korecollateral | `services/korecollateral` | python | 8 | Y | Y | - | - | - | - | PARTIAL |

### F70 — SECURITY (5 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreAegis.Module | `KoreAegis.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |
| KoreGuard.Module | `KoreGuard.Module` | csharp | 16 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreQuantum.Module | `KoreQuantum.Module` | csharp | 9 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreQuantum.Security | `KoreQuantum.Security` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| security | `charts/security` | none | 0 | - | - | Y | Y | Y | - | UNKNOWN |

### F71 — IDENTITY SECURITY (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreRecognition.Module | `KoreRecognition.Module` | csharp | 2 | - | Y | - | - | Y | - | PARTIAL |
| KoreVeritas.Module | `KoreVeritas.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |

### F72 — KEY MANAGEMENT (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreSafe.Module | `KoreSafe.Module` | csharp | 8 | - | Y | Y | Y | Y | - | PARTIAL |
| lick-dashboard | `services/lick-dashboard` | python | 6 | - | Y | - | - | Y | - | PARTIAL |
| lick-module | `charts/lick-module` | none | 0 | - | Y | - | - | Y | - | DUPLICATE |
| LICK.Module | `LICK.Module` | csharp | 28 | - | Y | Y | Y | Y | - | DUPLICATE |
| LICKCLI | `LICKCLI` | csharp | 1 | - | Y | Y | - | Y | - | PARTIAL |
| LICKSovereign.Module | `LICKSovereign.Module` | csharp | 14 | - | Y | Y | - | Y | Y | PARTIAL |
| mcp-lickdashboard-server | `Tools/mcp-lickdashboard-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| universal_lick | `universal_lick` | javascript | 3 | - | - | Y | Y | - | - | PARTIAL |

### F74 — POST-QUANTUM SECURITY (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| QuantumSovereignLauncher | `QuantumSovereignLauncher` | python | 12 | - | Y | - | - | - | - | PARTIAL |
| SatelliteMesh.Module | `SatelliteMesh.Module` | csharp | 4 | - | Y | Y | - | - | - | PARTIAL |

### F76 — OBSERVABILITY (10 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| autoheal-monitoring | `charts/autoheal-monitoring` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| KorePerformance.Benchmarking | `KorePerformance.Benchmarking` | csharp | 3 | - | Y | - | - | Y | - | PARTIAL |
| KorePerformance.Monitoring | `KorePerformance.Monitoring` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| mcp-omniview-server | `Tools/mcp-omniview-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| monitoring | `charts/monitoring` | python | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| Monitoring.Module | `Monitoring.Module` | csharp | 3 | - | Y | Y | Y | Y | - | PARTIAL |
| OmniView | `OmniView` | csharp | 39 | - | Y | Y | Y | Y | Y | DUPLICATE |
| omniview | `services/omniview` | csharp | 68 | - | Y | Y | Y | Y | Y | DUPLICATE |
| OmniView.Module | `OmniView.Module` | csharp | 30 | - | Y | Y | Y | Y | - | PARTIAL |
| prometheus | `charts/prometheus` | csharp | 1 | - | Y | Y | Y | Y | - | PARTIAL |

### F77 — SRE (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koredoctor | `cmd/koredoctor` | go | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| koredoctor-module | `charts/koredoctor-module` | none | 0 | - | Y | - | - | - | - | DUPLICATE |
| KoreDoctor.Module | `KoreDoctor.Module` | csharp | 7 | - | Y | Y | Y | Y | - | DUPLICATE |
| Watchdog.Module | `Watchdog.Module` | csharp | 27 | - | Y | Y | Y | Y | - | PARTIAL |

### F78 — DISASTER RECOVERY (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| DeadManSwitch.Module | `DeadManSwitch.Module` | csharp | 7 | - | Y | - | - | - | - | PARTIAL |

### F79 — AI GOVERNANCE (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| mcp-workiq-copilot-server | `Tools/mcp-workiq-copilot-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |

### F80 — B.R.Y.A.N. (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| BRYAN.Module | `BRYAN.Module` | csharp | 8 | - | Y | Y | Y | Y | - | PARTIAL |

### F81 — L.A.U.R.A. (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ALIE.Module | `ALIE.Module` | csharp | 42 | - | Y | Y | Y | Y | - | PARTIAL |
| LAURA.Module | `LAURA.Module` | csharp | 6 | - | Y | Y | Y | - | - | PARTIAL |

### F82 — L.I.F.E. (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| life-os | `services/life-os` | python | 1 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-life-os-server | `Tools/mcp-life-os-server` | typescript | 4 | Y | Y | - | Y | - | - | PARTIAL |

### F83 — CIVILIZATION SERVICES (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ApiKoreMesh.Module | `ApiKoreMesh.Module` | csharp | 3 | - | Y | Y | Y | Y | - | PARTIAL |
| GlobalMesh.Dashboard | `GlobalMesh.Dashboard` | typescript | 3 | - | Y | Y | - | Y | Y | PARTIAL |
| GlobalMesh.Module | `GlobalMesh.Module` | csharp | 7 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreMesh.Module | `KoreMesh.Module` | csharp | 10 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreNext.Module | `KoreNext.Module` | csharp | 4 | - | Y | Y | Y | - | - | PARTIAL |
| korenow | `src/korenow` | javascript | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreNow.Module | `KoreNow.Module` | csharp | 10 | - | Y | Y | Y | Y | - | PARTIAL |
| koreone-chip | `services/koreone-chip` | python | 11 | Y | Y | - | - | - | Y | PARTIAL |

### F84 — GOVERNMENT / SOVEREIGN SERVICES (6 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| GSSC.Module | `GSSC.Module` | csharp | 51 | - | Y | Y | Y | Y | - | PARTIAL |
| KCSA.Module | `KCSA.Module` | csharp | 5 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreNet.Sovereign | `src/KoreNet.Sovereign` | csharp | 9 | - | - | Y | Y | Y | - | PARTIAL |
| KoreNet.Sovereign.Core | `KoreNet.Sovereign.Core` | csharp | 48 | Y | Y | - | Y | Y | - | COMPLETE |
| mcp-sovereign-signing-server | `Tools/mcp-sovereign-signing-server` | typescript | 5 | Y | Y | - | - | Y | Y | COMPLETE |
| SovereignGlobal.Module | `SovereignGlobal.Module` | csharp | 5 | - | Y | - | Y | - | - | PARTIAL |

### F86 — BANKING PARTNERS (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Binance.Module | `Binance.Module` | csharp | 4 | - | Y | Y | Y | Y | - | PARTIAL |
| Kraken.Module | `Kraken.Module` | csharp | 4 | - | - | Y | Y | - | - | PARTIAL |

### F87 — CENTRAL-BANK INTERFACES (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| gbcc-dashboard | `services/gbcc-dashboard` | python | 6 | - | Y | - | - | Y | - | PARTIAL |
| GBCC.TransactionFlow | `GBCC.TransactionFlow` | csharp | 15 | - | Y | Y | Y | Y | - | PARTIAL |
| mcp-gbcc-server | `Tools/mcp-gbcc-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| RegulatoryGateway.Module | `RegulatoryGateway.Module` | csharp | 2 | - | Y | - | - | Y | - | PARTIAL |

### F88 — INSTITUTIONAL PARTNERS (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KESF.Module | `KESF.Module` | csharp | 4 | - | Y | Y | - | - | - | PARTIAL |

### F89 — DEVELOPER PLATFORM (83 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| benjii-controlplane | `Tools/benjii-controlplane` | typescript | 95 | Y | Y | - | Y | Y | Y | COMPLETE |
| clients | `clients` | csharp | 25 | Y | Y | Y | Y | Y | Y | COMPLETE |
| jwt-issuance-service | `Tools/jwt-issuance-service` | typescript | 6 | Y | Y | - | Y | - | Y | PARTIAL |
| kcm1-trading | `clients/kcm1-trading` | javascript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| KoreNet.TestClient | `src/KoreNet.TestClient` | csharp | 1 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-access-intelligence-server | `Tools/mcp-access-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-aml-intelligence-server | `Tools/mcp-aml-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-api-contract-intelligence-server | `Tools/mcp-api-contract-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-bob-server | `Tools/mcp-bob-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| mcp-capacity-intelligence-server | `Tools/mcp-capacity-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-carbon-intelligence-server | `Tools/mcp-carbon-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-churn-intelligence-server | `Tools/mcp-churn-intelligence-server` | typescript | 2 | - | Y | - | Y | - | - | PARTIAL |
| mcp-collective-intelligence-server | `Tools/mcp-collective-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-config-drift-intelligence-server | `Tools/mcp-config-drift-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-control-plane-server | `Tools/mcp-control-plane-server` | typescript | 7 | Y | Y | - | - | - | - | PARTIAL |
| mcp-coordinator-server | `Tools/mcp-coordinator-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-corridor-intelligence-server | `Tools/mcp-corridor-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-counterparty-intelligence-server | `Tools/mcp-counterparty-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-cx-intelligence-server | `Tools/mcp-cx-intelligence-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-data-quality-intelligence-server | `Tools/mcp-data-quality-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-devin-server | `Tools/mcp-devin-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-dr-intelligence-server | `Tools/mcp-dr-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-dream-server | `Tools/mcp-dream-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-economic-brain-server | `Tools/mcp-economic-brain-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-enterprise-kg-server | `Tools/mcp-enterprise-kg-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-enterprise-operations-server | `Tools/mcp-enterprise-operations-server` | typescript | 1 | - | Y | - | - | - | - | PARTIAL |
| mcp-eventbus-server | `Tools/mcp-eventbus-server` | typescript | 8 | Y | Y | - | - | - | - | PARTIAL |
| mcp-eventgrid-server | `Tools/mcp-eventgrid-server` | typescript | 1 | - | Y | - | - | - | - | PARTIAL |
| mcp-fabric-proxy-server | `Tools/mcp-fabric-proxy-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-finops-intelligence-server | `Tools/mcp-finops-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-forex-server | `Tools/mcp-forex-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-foundry-toolkit-server | `Tools/mcp-foundry-toolkit-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-fraud-intelligence-server | `Tools/mcp-fraud-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-fundstracker-server | `Tools/mcp-fundstracker-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-github-server | `Tools/mcp-github-server` | typescript | 7 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-golive-server | `Tools/mcp-golive-server` | typescript | 2 | - | Y | - | - | - | Y | PARTIAL |
| mcp-graph-server | `Tools/mcp-graph-server` | typescript | 8 | Y | Y | Y | - | - | - | PARTIAL |
| mcp-incident-pattern-intelligence-server | `Tools/mcp-incident-pattern-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-intent-server | `Tools/mcp-intent-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-knowledge-graph-server | `Tools/mcp-knowledge-graph-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-koreaudit-server | `Tools/mcp-koreaudit-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-korehq-server | `Tools/mcp-korehq-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-korenet-server | `Tools/mcp-korenet-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-koreops-server | `Tools/mcp-koreops-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-kors-server | `Tools/mcp-kors-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-kyc-intelligence-server | `Tools/mcp-kyc-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-lineage-intelligence-server | `Tools/mcp-lineage-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-logicapps-server | `Tools/mcp-logicapps-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-memory-server | `Tools/mcp-memory-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-network-intelligence-server | `Tools/mcp-network-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-obs-coverage-intelligence-server | `Tools/mcp-obs-coverage-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-onboarding-server | `Tools/mcp-onboarding-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-onekore-server | `Tools/mcp-onekore-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-pnr-server | `Tools/mcp-pnr-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-postgres-server | `Tools/mcp-postgres-server` | typescript | 3 | Y | Y | - | - | - | - | PARTIAL |
| mcp-presence-server | `Tools/mcp-presence-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-recon-intelligence-server | `Tools/mcp-recon-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-redis-server | `Tools/mcp-redis-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-regreporting-intelligence-server | `Tools/mcp-regreporting-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-release-intelligence-server | `Tools/mcp-release-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-residency-intelligence-server | `Tools/mcp-residency-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-resilience-intelligence-server | `Tools/mcp-resilience-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-sanctions-intelligence-server | `Tools/mcp-sanctions-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-secrets-intelligence-server | `Tools/mcp-secrets-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-self-healing-server | `Tools/mcp-self-healing-server` | typescript | 4 | Y | Y | - | Y | Y | - | COMPLETE |
| mcp-servicebus-server | `Tools/mcp-servicebus-server` | typescript | 1 | - | Y | - | - | - | - | PARTIAL |
| mcp-simulation-server | `Tools/mcp-simulation-server` | typescript | 6 | Y | Y | - | - | Y | Y | COMPLETE |
| mcp-skills-server | `Tools/mcp-skills-server` | typescript | 2 | - | Y | - | Y | - | - | PARTIAL |
| mcp-slo-intelligence-server | `Tools/mcp-slo-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-software-factory-server | `Tools/mcp-software-factory-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-stablecoin-server | `Tools/mcp-stablecoin-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-suite-products-server | `Tools/mcp-suite-products-server` | typescript | 1 | - | Y | - | - | - | - | PARTIAL |
| mcp-supplychain-intelligence-server | `Tools/mcp-supplychain-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-surveillance-intelligence-server | `Tools/mcp-surveillance-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-testing-server | `Tools/mcp-testing-server` | typescript | 2 | - | Y | - | Y | - | - | PARTIAL |
| mcp-ull-server | `Tools/mcp-ull-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-vectormesh-server | `Tools/mcp-vectormesh-server` | typescript | 5 | Y | Y | - | Y | Y | - | COMPLETE |
| mcp-vendor-intelligence-server | `Tools/mcp-vendor-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-workiq-onedrive-server | `Tools/mcp-workiq-onedrive-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| mcp-workiq-sharepoint-server | `Tools/mcp-workiq-sharepoint-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| mcp-workiq-teams-server | `Tools/mcp-workiq-teams-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| runbook-executor | `Tools/runbook-executor` | typescript | 189 | Y | Y | - | Y | Y | Y | COMPLETE |
| Tools | `Tools` | typescript | 648 | Y | Y | Y | Y | Y | Y | COMPLETE |

### F90 — API / SDK (9 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| _publish_api_ctx | `_publish_api_ctx` | javascript | 1 | - | Y | - | - | - | - | PARTIAL |
| api | `api` | python | 73 | Y | Y | - | - | - | - | PARTIAL |
| api-gateway | `charts/api-gateway` | none | 0 | - | - | Y | Y | Y | - | UNKNOWN |
| business-suite-api | `services/business-suite-api` | python | 1 | - | Y | - | - | Y | Y | PARTIAL |
| Explorer.ApiGateway | `src/Explorer.ApiGateway` | csharp | 2 | - | Y | - | - | - | - | PARTIAL |
| korenet-api | `charts/korenet-api` | none | 0 | - | Y | Y | Y | Y | - | DUPLICATE |
| KoreNet.Correspondent.Api | `src/KoreNet.Correspondent.Api` | csharp | 8 | - | - | - | Y | - | - | PARTIAL |
| mt910-force-api | `services/mt910-force-api` | python | 1 | - | Y | - | - | Y | - | PARTIAL |
| v13api | `v13api` | python | 9 | Y | Y | Y | - | Y | - | COMPLETE |

### F91 — DATA PLATFORM (7 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Common.Fabric | `Common.Fabric` | csharp | 626 | Y | Y | Y | Y | Y | Y | COMPLETE |
| database | `services/database` | python | 5 | Y | - | Y | Y | Y | - | DUPLICATE |
| database | `charts/database` | none | 0 | - | - | Y | Y | Y | - | DUPLICATE |
| fabric-data | `charts/fabric-data` | none | 0 | - | Y | Y | Y | Y | - | DUPLICATE |
| Fabric.Data | `Fabric.Data` | csharp | 349 | - | Y | Y | Y | Y | - | DUPLICATE |
| FinancialDataProviders.Module | `FinancialDataProviders.Module` | csharp | 15 | - | Y | Y | - | - | - | PARTIAL |
| MicrosoftFabric.Integration.Module | `MicrosoftFabric.Integration.Module` | csharp | 10 | Y | Y | Y | - | Y | - | COMPLETE |

### F92 — EVENT PLATFORM (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AzureEventGrid.Integration.Module | `AzureEventGrid.Integration.Module` | csharp | 7 | - | Y | Y | - | Y | - | PARTIAL |
| SignalR.Integration.Module | `SignalR.Integration.Module` | csharp | 7 | - | Y | Y | - | Y | - | PARTIAL |

### F93 — WORKFLOW PLATFORM (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| runbooks | `runbooks` | python | 15 | - | - | Y | Y | Y | - | PARTIAL |
| workflow-job | `charts/workflow-job` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |

### F94 — ADMINISTRATION (31 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| admin-portal | `services/admin-portal` | python | 12 | Y | Y | Y | Y | Y | - | DUPLICATE |
| AdminPortal | `AdminPortal` | typescript | 35 | Y | Y | Y | - | Y | - | DUPLICATE |
| africa-dashboard | `services/africa-dashboard` | python | 1 | - | Y | Y | Y | Y | - | DUPLICATE |
| africa-dashboard | `charts/africa-dashboard` | none | 0 | - | Y | Y | Y | Y | - | DUPLICATE |
| aile-dashboard | `services/aile-dashboard` | python | 8 | Y | Y | - | - | Y | - | COMPLETE |
| auth-dashboard | `services/auth-dashboard` | python | 6 | - | Y | - | - | Y | - | PARTIAL |
| benjii-dashboard | `services/benjii-dashboard` | python | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| business-suite-portal | `services/business-suite-portal` | python | 4 | - | Y | Y | - | Y | - | PARTIAL |
| card-pairing-portal | `portals/card-pairing-portal` | typescript | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| CardManagementPortal.Module | `CardManagementPortal.Module` | csharp | 32 | - | Y | - | - | Y | - | PARTIAL |
| cards-portal | `portals/cards-portal` | typescript | 7 | - | Y | Y | Y | Y | - | PARTIAL |
| command-dashboard | `services/command-dashboard` | python | 11 | Y | Y | Y | Y | Y | - | COMPLETE |
| crm-portal | `services/crm-portal` | python | 21 | Y | Y | Y | Y | Y | - | COMPLETE |
| customer-portal | `services/customer-portal` | python | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| dex-dashboard | `services/dex-dashboard` | python | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| exchange-dashboard | `services/exchange-dashboard` | python | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| gadget-portal | `services/gadget-portal` | typescript | 7 | Y | Y | - | Y | Y | Y | COMPLETE |
| grafana-dashboard | `charts/grafana-dashboard` | none | 0 | - | Y | Y | - | Y | - | UNKNOWN |
| irr-dashboard | `services/irr-dashboard` | python | 6 | - | Y | - | - | Y | - | PARTIAL |
| itt-dashboard | `itt-dashboard` | python | 2 | - | Y | Y | - | Y | - | PARTIAL |
| kip-dashboard | `services/kip-dashboard` | python | 6 | - | Y | - | - | Y | - | PARTIAL |
| korenet_portal | `korenet_portal` | python | 43 | Y | Y | Y | Y | Y | Y | COMPLETE |
| ncd-portal | `services/ncd-portal` | python | 23 | Y | Y | Y | Y | Y | - | COMPLETE |
| OmegaOmega.KoreNet.PortalModule | `OmegaOmega.KoreNet.PortalModule` | csharp | 60 | Y | Y | Y | Y | Y | - | COMPLETE |
| onboarding-portal | `services/onboarding-portal` | python | 6 | - | Y | Y | - | Y | - | PARTIAL |
| one-dashboard | `services/one-dashboard` | python | 10 | Y | Y | Y | - | Y | - | COMPLETE |
| overdraft-dashboard | `services/overdraft-dashboard` | python | 7 | - | Y | - | - | Y | - | PARTIAL |
| portals | `portals` | typescript | 13 | - | Y | Y | Y | Y | - | PARTIAL |
| superadmin-dashboard | `services/superadmin-dashboard` | python | 12 | Y | Y | Y | Y | Y | - | COMPLETE |
| user-portal | `user-portal` | javascript | 10 | - | Y | Y | - | - | Y | PARTIAL |
| wise-portal | `services/wise-portal` | python | 4 | - | Y | Y | - | - | - | PARTIAL |

### F95 — REPORTING (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreAudit.Module | `KoreAudit.Module` | csharp | 11 | - | Y | Y | Y | Y | - | PARTIAL |

### F96 — LEGAL / CONTRACT MANAGEMENT (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| SmartContractDeployment.Module | `SmartContractDeployment.Module` | csharp | 4 | - | - | Y | Y | - | - | PARTIAL |
| SmartContracts.Module | `SmartContracts.Module` | csharp | 8 | - | Y | Y | Y | Y | - | PARTIAL |
| UCC.Module | `UCC.Module` | csharp | 10 | - | Y | - | - | Y | - | PARTIAL |

### F98 — RISK MANAGEMENT (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| InspectorGadget.Module | `InspectorGadget.Module` | csharp | 24 | - | Y | Y | Y | Y | - | PARTIAL |
| InspectorGadget.Web | `InspectorGadget.Web` | typescript | 25 | - | Y | - | - | Y | - | PARTIAL |
| Quest.Module | `Quest.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |

### F99 — AML / CFT / SANCTIONS (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| SniffSniff.Module | `SniffSniff.Module` | csharp | 5 | - | Y | Y | Y | Y | - | PARTIAL |

### F100 — PROGRAMME GOVERNANCE (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreOps.Module | `KoreOps.Module` | csharp | 5 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreOps.PNR.Module | `KoreOps.PNR.Module` | csharp | 33 | Y | - | - | Y | Y | - | COMPLETE |
| KoreOps.PNR.StandaloneHost | `KoreOps.PNR.StandaloneHost` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| KORS.GoLive.Module | `KORS.GoLive.Module` | csharp | 38 | Y | Y | - | Y | Y | - | COMPLETE |
