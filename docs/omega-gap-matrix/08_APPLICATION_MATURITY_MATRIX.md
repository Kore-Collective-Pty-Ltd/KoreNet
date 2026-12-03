# 08 — APPLICATION MATURITY MATRIX

715 deployable applications, grouped by primary family

**Generated:** 2026-12-03T08:41:54Z  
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
| PACKAGING | a chart or manifest directory. It carries no source because packaging is what it is, so it is neither assessable nor a finding. |
| UNKNOWN | a build manifest or Dockerfile exists but there is no recognisable source, and it is not packaging. This population is where a stub-image factory hides. |
| TEST_ONLY | test project. |

## Estate totals

| Measure | Count | Share |
|---|---|---|
| Applications | 715 | 100% |
| With tests | 530 | 74% |
| Referenced in CI | 452 | 63% |
| With README | 114 | 16% |
| Status UNKNOWN | 1 | 0% |

263 deployable applications are not referenced by any CI workflow. Those can drift from
their built artifact without anything detecting it — the mechanism behind the stale-tag and
stub-image incidents recorded in this repository.

## By family

### F01 — KORE NATION CORE (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNation.Genesis.Module | `KoreNation.Genesis.Module` | csharp | 12 | Y | Y | - | - | - | - | PARTIAL |
| KoreNation.Module | `KoreNation.Module` | csharp | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-korenation-server | `Tools/mcp-korenation-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F02 — KORENET (215 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| _publish_msteams_tmp | `_publish_msteams_tmp` | none | 0 | - | Y | - | - | - | - | PACKAGING |
| afri-commodity-nexus | `charts/afri-commodity-nexus` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| afri-token | `charts/afri-token` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| african-ai-engine | `services/african-ai-engine` | python | 5 | Y | Y | Y | Y | Y | - | DUPLICATE |
| apex-elite-console | `services/apex-elite-console` | python | 4 | Y | Y | Y | Y | - | - | PARTIAL |
| apps | `apps` | typescript | 81 | Y | Y | Y | Y | Y | Y | COMPLETE |
| arena | `services/arena` | python | 16 | Y | Y | Y | Y | - | - | PARTIAL |
| auth | `services/auth` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| benjii-orchestrator | `apps/benjii-orchestrator` | typescript | 29 | - | - | - | Y | - | Y | PARTIAL |
| benjii-prime | `services/benjii-prime` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| BitcoinService.Module | `BitcoinService.Module` | javascript | 25 | Y | Y | Y | Y | Y | Y | COMPLETE |
| build-stage-edge | `build-stage-edge` | python | 17 | - | Y | - | - | Y | Y | PARTIAL |
| bullion-backed-carbon | `charts/bullion-backed-carbon` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| canvases | `canvases` | typescript | 10 | Y | Y | - | - | - | - | PARTIAL |
| carbon-credits | `charts/carbon-credits` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| CardCorrespondence.Module | `CardCorrespondence.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| CardProcessor.Module | `CardProcessor.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| chaincode | `chaincode` | python | 3 | Y | - | - | Y | - | - | PARTIAL |
| charts | `charts` | python | 59 | Y | Y | Y | Y | Y | - | COMPLETE |
| chat-gateway | `services/chat-gateway` | python | 40 | Y | Y | - | Y | Y | Y | COMPLETE |
| cmd | `cmd` | go | 2 | Y | Y | - | - | - | - | PARTIAL |
| Common.Eventing | `src/Common.Eventing` | csharp | 9 | - | Y | - | - | Y | - | PARTIAL |
| community-projects-tax | `charts/community-projects-tax` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| Complete_Investec_Deliverables_Final | `Complete_Investec_Deliverables_Final` | sql | 3 | Y | Y | - | - | - | Y | PARTIAL |
| config | `config` | python | 6 | Y | - | Y | Y | Y | Y | COMPLETE |
| controlcenter | `charts/controlcenter` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| core | `core` | python | 17 | Y | Y | Y | Y | Y | - | DUPLICATE |
| core | `src/core` | solidity | 3 | - | - | Y | Y | Y | - | DUPLICATE |
| CorridorManagement.Module | `CorridorManagement.Module` | csharp | 9 | Y | Y | - | - | - | - | PARTIAL |
| cryptohost-service | `charts/cryptohost-service` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| CryptoHostService.Module | `CryptoHostService.Module` | javascript | 33 | Y | Y | Y | Y | Y | Y | COMPLETE |
| deploy | `deploy` | python | 22 | Y | Y | Y | Y | Y | Y | COMPLETE |
| deploy-job | `charts/deploy-job` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| deploy_packages | `deploy_packages` | python | 1 | Y | - | Y | Y | - | Y | PARTIAL |
| deployments | `deployments` | python | 3 | Y | - | Y | Y | Y | - | COMPLETE |
| diamond-certification | `charts/diamond-certification` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| docs | `docs` | python | 91 | Y | - | Y | Y | Y | Y | COMPLETE |
| Documentation | `Documentation` | python | 3 | Y | - | Y | Y | Y | Y | COMPLETE |
| ecostress-lab | `services/ecostress-lab` | python | 5 | Y | Y | - | Y | Y | - | COMPLETE |
| edge-gateway | `services/edge-gateway` | python | 7 | Y | Y | - | Y | Y | Y | COMPLETE |
| EdgeNode.Service | `EdgeNode.Service` | csharp | 18 | Y | Y | Y | - | Y | - | COMPLETE |
| email-service | `email-service` | python | 2 | Y | Y | - | Y | Y | - | COMPLETE |
| energy-credits | `charts/energy-credits` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| ESSL | `ESSL` | python | 73 | Y | Y | Y | Y | - | Y | PARTIAL |
| estate | `estate` | sql | 3 | Y | - | Y | Y | Y | Y | COMPLETE |
| EternalDragon.Module | `EternalDragon.Module` | csharp | 8 | Y | Y | Y | - | - | - | PARTIAL |
| EternalGateway.Module | `EternalGateway.Module` | csharp | 6 | Y | Y | - | - | Y | - | COMPLETE |
| ethereum-node | `charts/ethereum-node` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| Extensions.Module | `Extensions.Module` | csharp | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| external_integrations | `services/external_integrations` | python | 22 | Y | Y | - | Y | Y | Y | COMPLETE |
| finalisation-orchestrator | `services/finalisation-orchestrator` | python | 12 | Y | Y | - | Y | - | - | PARTIAL |
| fnb-edge | `services/fnb-edge` | python | 8 | Y | Y | - | Y | Y | Y | COMPLETE |
| fnb-qa-harness | `services/fnb-qa-harness` | python | 8 | Y | Y | - | Y | - | Y | PARTIAL |
| form-43-101 | `charts/form-43-101` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| frontend | `frontend` | typescript | 46 | Y | Y | Y | Y | Y | - | COMPLETE |
| fux-token | `charts/fux-token` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| FX.Module | `FX.Module` | csharp | 10 | Y | Y | Y | - | Y | - | COMPLETE |
| GeneralBenjii.Allocation.Module | `GeneralBenjii.Allocation.Module` | csharp | 5 | Y | Y | - | - | - | - | PARTIAL |
| GeneralBenjii.CommandCenter.Module | `GeneralBenjii.CommandCenter.Module` | csharp | 5 | Y | Y | - | Y | - | - | PARTIAL |
| gfv-tokens | `charts/gfv-tokens` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| gold-tourism | `charts/gold-tourism` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| golden-age-system | `services/golden-age-system` | python | 17 | Y | Y | - | Y | - | Y | PARTIAL |
| help-token | `charts/help-token` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| Hummingbird.Module | `Hummingbird.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| infra | `infra` | javascript | 18 | Y | Y | Y | Y | Y | Y | COMPLETE |
| Infrastructure | `Infrastructure` | python | 51 | Y | Y | Y | Y | Y | Y | DUPLICATE |
| infrastructure | `src/infrastructure` | typescript | 3 | - | - | Y | Y | Y | - | DUPLICATE |
| Integrations.Module | `Integrations.Module` | csharp | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| internal | `internal` | go | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| investec-pb | `services/investec-pb` | python | 7 | Y | Y | - | Y | Y | Y | COMPLETE |
| inward-collector | `services/inward-collector` | python | 9 | Y | Y | - | Y | - | Y | PARTIAL |
| inward-confirmation-ingestor | `services/inward-confirmation-ingestor` | python | 24 | Y | Y | - | Y | - | - | PARTIAL |
| iot-rfid-tracking | `charts/iot-rfid-tracking` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| k8s | `k8s` | python | 1 | Y | - | - | Y | - | Y | PARTIAL |
| k8s-deploy | `k8s-deploy` | python | 1 | Y | Y | - | Y | - | - | PARTIAL |
| kalef | `services/kalef` | python | 26 | Y | - | Y | - | Y | Y | COMPLETE |
| KCM1_LAUNCH | `KCM1_LAUNCH` | javascript | 9 | Y | Y | Y | Y | - | - | PARTIAL |
| KMA.Module | `KMA.Module` | csharp | 23 | Y | Y | - | - | Y | - | COMPLETE |
| korebilling | `services/korebilling` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| korecard-issuing | `services/korecard-issuing` | python | 12 | Y | Y | - | Y | - | - | PARTIAL |
| KoreCard.Module | `KoreCard.Module` | csharp | 27 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreCardGateway.Module | `KoreCardGateway.Module` | csharp | 19 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreCardOrchestrator.Module | `KoreCardOrchestrator.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| korecert | `services/korecert` | python | 2 | Y | Y | - | Y | - | - | PARTIAL |
| korecollect | `services/korecollect` | python | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreConsensus.Module | `KoreConsensus.Module` | csharp | 2 | Y | Y | - | - | Y | - | COMPLETE |
| KoreConsensus.Rootmetric | `KoreConsensus.Rootmetric` | csharp | 2 | Y | Y | - | - | Y | - | COMPLETE |
| KoreCRM.Module | `KoreCRM.Module` | csharp | 11 | Y | Y | Y | Y | - | - | PARTIAL |
| korecustody | `services/korecustody` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| KoreEcoSystem | `KoreEcoSystem` | csharp | 424 | Y | Y | Y | Y | Y | Y | COMPLETE |
| korefees | `services/korefees` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| koregl | `services/koregl` | python | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreGlobal.Module | `KoreGlobal.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| koreinsure | `services/koreinsure` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| koreinternal | `services/koreinternal` | python | 2 | - | Y | - | - | - | - | PARTIAL |
| korelend-platform | `services/korelend-platform` | python | 11 | Y | Y | - | Y | - | - | PARTIAL |
| korelimit | `services/korelimit` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| KoreNet | `src/KoreNet` | csharp | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| korenet-migrations | `charts/korenet-migrations` | none | 0 | - | - | Y | - | - | - | PACKAGING |
| korenet-omega777 | `korenet-omega777` | python | 66 | Y | Y | Y | Y | - | Y | PARTIAL |
| korenet-prime | `services/korenet-prime` | python | 38 | Y | Y | - | Y | Y | Y | COMPLETE |
| korenet-umbrella | `charts/korenet-umbrella` | none | 0 | - | - | Y | Y | Y | - | PACKAGING |
| KoreNet.AccountsOrchestrator.Module | `KoreNet.AccountsOrchestrator.Module` | csharp | 56 | Y | Y | - | - | Y | - | COMPLETE |
| KoreNet.Activation | `src/KoreNet.Activation` | csharp | 10 | - | Y | - | Y | Y | - | PARTIAL |
| KoreNet.API | `KoreNet.API` | csharp | 1408 | Y | Y | Y | Y | Y | Y | COMPLETE |
| KoreNet.API.BounceHarness | `KoreNet.API.BounceHarness` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| KoreNet.Api.Client | `src/KoreNet.Api.Client` | csharp | 19 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreNet.API.HealthProbe | `KoreNet.API.HealthProbe` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| KoreNet.AzureSql | `src/KoreNet.AzureSql` | csharp | 62 | - | - | - | Y | Y | - | PARTIAL |
| KoreNet.AzureSql.Host | `src/KoreNet.AzureSql.Host` | csharp | 2 | - | Y | - | Y | Y | - | PARTIAL |
| KoreNet.Blockchain | `KoreNet.Blockchain` | javascript | 177 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreNet.Config | `KoreNet.Config` | csharp | 8 | Y | - | Y | Y | - | - | DUPLICATE |
| KoreNet.Config | `src/KoreNet.Config` | csharp | 7 | - | - | Y | Y | - | - | DUPLICATE |
| KoreNet.Data | `KoreNet.Data` | csharp | 6 | Y | Y | Y | Y | Y | - | DUPLICATE |
| KoreNet.Data | `src/KoreNet.Data` | csharp | 28 | - | - | Y | Y | Y | - | DUPLICATE |
| KoreNet.ForensicPack | `src/KoreNet.ForensicPack` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.Forensics | `src/KoreNet.Forensics` | csharp | 7 | - | Y | - | - | Y | - | PARTIAL |
| KoreNet.Ksscp.Functions | `src/KoreNet.Ksscp.Functions` | csharp | 2 | - | Y | - | - | - | - | PARTIAL |
| KoreNet.Ksscp.Sidecar | `src/KoreNet.Ksscp.Sidecar` | csharp | 1 | - | Y | - | - | - | - | PARTIAL |
| KoreNet.OmegaEngine | `KoreNet.OmegaEngine` | csharp | 87 | Y | - | Y | - | Y | - | COMPLETE |
| KoreNet.OmegaEngine.Host | `KoreNet.OmegaEngine.Host` | csharp | 2 | - | Y | Y | - | Y | - | PARTIAL |
| KoreNet.Ops.Workers | `src/KoreNet.Ops.Workers` | csharp | 6 | - | Y | - | - | - | - | PARTIAL |
| KoreNet.Platform | `KoreNet.Platform` | csharp | 30 | Y | - | - | Y | Y | Y | COMPLETE |
| KoreNet.Platform.Host | `KoreNet.Platform.Host` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| KoreNet.Posting | `src/KoreNet.Posting` | csharp | 16 | - | Y | - | Y | Y | - | PARTIAL |
| KoreNet.StripeWebhook | `KoreNet.StripeWebhook` | csharp | 2 | Y | Y | - | - | Y | - | COMPLETE |
| KoreNet.Teams | `KoreNet.Teams` | csharp | 25 | Y | - | - | Y | Y | - | COMPLETE |
| KoreNet.Topology | `KoreNet.Topology` | csharp | 6 | Y | - | Y | Y | - | - | PARTIAL |
| KoreNet.Workers | `KoreNet.Workers` | csharp | 1 | - | - | - | Y | - | - | PARTIAL |
| korenet_autonomous_final (1) | `korenet_autonomous_final (1)` | python | 2 | Y | Y | - | Y | - | - | PARTIAL |
| korenet_infrastructure | `korenet_infrastructure` | python | 5818 | Y | Y | Y | Y | Y | Y | COMPLETE |
| KoreNetMobileApp | `KoreNetMobileApp` | csharp | 91 | Y | Y | - | - | Y | - | COMPLETE |
| korepipeline | `services/korepipeline` | python | 2 | Y | Y | - | Y | - | - | PARTIAL |
| KorePraetor.Module | `KorePraetor.Module` | csharp | 7 | Y | Y | Y | Y | - | - | PARTIAL |
| korepricing | `services/korepricing` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| korerecon | `services/korerecon` | python | 12 | Y | Y | Y | Y | Y | - | COMPLETE |
| korerecon-ops | `services/korerecon-ops` | python | 2 | Y | Y | - | - | - | - | PARTIAL |
| korereg | `services/korereg` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| KoreS2SIBAN.Module | `KoreS2SIBAN.Module` | csharp | 11 | Y | Y | Y | Y | Y | - | COMPLETE |
| koresettle | `services/koresettle` | python | 2 | Y | Y | Y | Y | Y | - | COMPLETE |
| koreshadow | `services/koreshadow` | python | 2 | Y | Y | - | - | - | - | PARTIAL |
| KoreSshDelivery.Module | `KoreSshDelivery.Module` | csharp | 7 | Y | Y | Y | Y | Y | - | COMPLETE |
| koretax | `services/koretax` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| KoreTunnel.Module | `KoreTunnel.Module` | csharp | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreVirtualCardManager.Module | `KoreVirtualCardManager.Module` | csharp | 7 | Y | Y | Y | Y | Y | - | COMPLETE |
| livinci-orchestrator | `services/livinci-orchestrator` | python | 3 | Y | Y | - | Y | - | - | PARTIAL |
| manifests | `manifests` | sql | 2 | Y | - | Y | Y | Y | - | COMPLETE |
| mcp-entra-edge | `services/mcp-entra-edge` | python | 2 | - | Y | - | - | Y | - | PARTIAL |
| migration-runner | `charts/migration-runner` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| migrations-sql | `migrations-sql` | sql | 29 | Y | Y | - | - | - | - | PARTIAL |
| MLG.AnomalyHunt.Module | `MLG.AnomalyHunt.Module` | csharp | 24 | Y | Y | - | - | - | Y | PARTIAL |
| modules | `src/modules` | csharp | 484 | Y | Y | Y | Y | Y | - | COMPLETE |
| MSTeamsNotification.Module | `MSTeamsNotification.Module` | csharp | 35 | Y | Y | Y | Y | Y | Y | COMPLETE |
| NCD_Issuance_Orchestrator_Pack | `NCD_Issuance_Orchestrator_Pack` | python | 7 | Y | - | - | Y | - | Y | PARTIAL |
| NetworkTokenService.Module | `NetworkTokenService.Module` | csharp | 3 | Y | Y | - | - | - | - | PARTIAL |
| NodeManagement.Module | `NodeManagement.Module` | csharp | 9 | Y | Y | - | - | - | - | PARTIAL |
| nomfc-community | `charts/nomfc-community` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| nostro-operations | `nostro-operations` | python | 8 | Y | Y | - | Y | Y | Y | COMPLETE |
| ObserverNode.Module | `ObserverNode.Module` | csharp | 2 | - | Y | - | - | Y | - | PARTIAL |
| omega-evolution | `services/omega-evolution` | none | 0 | - | Y | - | Y | - | - | PACKAGING |
| omega10 | `services/omega10` | python | 194 | Y | Y | - | Y | Y | Y | COMPLETE |
| omega20 | `services/omega20` | python | 354 | Y | Y | - | Y | Y | - | COMPLETE |
| omega30 | `services/omega30` | python | 173 | Y | Y | - | Y | Y | - | COMPLETE |
| omega40 | `services/omega40` | python | 67 | Y | Y | - | Y | Y | - | COMPLETE |
| omegaprime | `services/omegaprime` | python | 17 | Y | Y | - | Y | Y | Y | COMPLETE |
| One.KoreNet.Module | `One.KoreNet.Module` | csharp | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| Operations | `Operations` | sql | 6 | Y | - | Y | Y | Y | Y | COMPLETE |
| ops | `ops` | python | 19 | Y | Y | - | Y | - | Y | PARTIAL |
| orchestration | `orchestration` | python | 1 | Y | Y | Y | Y | Y | Y | COMPLETE |
| orchestration-service | `orchestration-service` | python | 4 | Y | Y | - | - | Y | - | COMPLETE |
| patch | `patch` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| patches | `patches` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| physical-storage-network | `charts/physical-storage-network` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| postman | `services/postman` | python | 6 | Y | Y | - | Y | - | - | PARTIAL |
| proof | `proof` | python | 3 | Y | - | Y | Y | Y | - | COMPLETE |
| qsm-relay | `services/qsm-relay` | python | 2 | - | Y | - | Y | - | - | PARTIAL |
| release | `release` | python | 1 | Y | Y | Y | Y | Y | Y | COMPLETE |
| retired | `retired` | sql | 40 | Y | - | Y | Y | Y | - | COMPLETE |
| Rtn.Module | `Rtn.Module` | csharp | 14 | Y | - | - | Y | - | - | PARTIAL |
| sars-efiling | `services/sars-efiling` | python | 9 | Y | Y | Y | - | - | - | PARTIAL |
| sb-edge | `services/sb-edge` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| sb-event-archiver | `services/sb-event-archiver` | python | 3 | Y | Y | - | - | - | Y | PARTIAL |
| Scripts | `Scripts` | python | 1216 | Y | Y | Y | Y | Y | Y | COMPLETE |
| search-events | `services/search-events` | python | 8 | Y | Y | - | Y | Y | Y | COMPLETE |
| services | `services` | python | 2375 | Y | Y | Y | Y | Y | Y | DUPLICATE |
| services | `src/services` | typescript | 7 | - | Y | Y | Y | Y | - | DUPLICATE |
| shadow-balancing | `charts/shadow-balancing` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| shared | `services/shared` | python | 117 | Y | - | Y | Y | Y | - | COMPLETE |
| site | `site` | python | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| skr-issuance | `charts/skr-issuance` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| spot-commodity-exchange | `charts/spot-commodity-exchange` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| src | `src` | csharp | 1161 | Y | Y | - | Y | - | Y | PARTIAL |
| stablecoin-module | `charts/stablecoin-module` | python | 1 | Y | Y | - | - | - | - | PARTIAL |
| Stablecoin.Module | `Stablecoin.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| stripe-webhook-injector | `services/stripe-webhook-injector` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| supernode-autoops | `services/supernode-autoops` | python | 12 | Y | Y | - | - | Y | Y | COMPLETE |
| Supersonic.Module | `Supersonic.Module` | csharp | 5 | Y | Y | Y | Y | Y | - | COMPLETE |
| sustainable-gold | `charts/sustainable-gold` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| symbolic | `symbolic` | python | 38 | - | - | Y | Y | Y | - | PARTIAL |
| teams-inbound-responder | `services/teams-inbound-responder` | typescript | 7 | Y | Y | - | Y | - | - | PARTIAL |
| Teams.Integration.Module | `Teams.Integration.Module` | csharp | 9 | Y | Y | - | Y | Y | Y | COMPLETE |
| tenant-platform | `services/tenant-platform` | python | 7 | Y | Y | - | Y | - | - | PARTIAL |
| TestCanonical | `TestCanonical` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| tier-one-trading | `services/tier-one-trading` | python | 19 | Y | Y | - | Y | Y | Y | COMPLETE |
| UAL.Module | `UAL.Module` | csharp | 6 | Y | Y | - | - | Y | - | COMPLETE |
| UFG.Module | `UFG.Module` | csharp | 7 | Y | Y | - | - | Y | - | COMPLETE |
| ULL.Module | `ULL.Module` | csharp | 8 | Y | Y | Y | - | Y | - | COMPLETE |
| UMA.Module | `UMA.Module` | csharp | 16 | Y | Y | - | - | Y | - | COMPLETE |
| umbrella-services | `umbrella-services` | csharp | 4 | Y | Y | - | - | Y | - | COMPLETE |
| UnifiedAccountView.Module | `UnifiedAccountView.Module` | csharp | 9 | Y | Y | - | - | - | - | PARTIAL |
| UniversalOnboarding.Module | `UniversalOnboarding.Module` | csharp | 186 | Y | Y | - | - | - | - | PARTIAL |
| usettl-control-plane | `services/usettl-control-plane` | python | 2 | - | Y | Y | - | Y | - | PARTIAL |
| vale | `charts/vale` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| Validation.Module | `Validation.Module` | csharp | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| WCF-Integration | `WCF-Integration` | csharp | 21 | Y | Y | - | Y | - | Y | PARTIAL |

### F03 — KORECHAIN (9 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| BlockchainMonitor.Module | `BlockchainMonitor.Module` | csharp | 20 | Y | Y | Y | Y | Y | Y | COMPLETE |
| ChainDeployment.Module | `ChainDeployment.Module` | csharp | 5 | Y | Y | Y | - | - | - | PARTIAL |
| korechain-api | `charts/korechain-api` | python | 2 | Y | Y | Y | Y | Y | - | COMPLETE |
| korechain-listener | `charts/korechain-listener` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| korechain-settlement | `services/korechain-settlement` | python | 8 | Y | Y | - | Y | Y | - | COMPLETE |
| KoreChain.Module | `KoreChain.Module` | csharp | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreChain.Orchestration.Module | `KoreChain.Orchestration.Module` | csharp | 5 | Y | Y | - | - | - | - | PARTIAL |
| KoreChain.Validators | `KoreChain.Validators` | csharp | 130 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-blockchainmonitor-server | `Tools/mcp-blockchainmonitor-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F04 — KOREID (7 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koreid-bank-settlement-control | `apps/koreid-bank-settlement-control` | typescript | 24 | - | - | - | Y | - | Y | PARTIAL |
| koreid-module | `charts/koreid-module` | python | 1 | Y | Y | - | - | - | - | PARTIAL |
| koreid-platform | `services/koreid-platform` | python | 12 | Y | Y | - | Y | - | - | PARTIAL |
| koreid-portal | `koreid-portal` | typescript | 9 | Y | Y | - | - | Y | - | COMPLETE |
| KoreID.Module | `KoreID.Module` | csharp | 19 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreIdBankSettlement.Module | `KoreIdBankSettlement.Module` | csharp | 17 | Y | Y | - | - | - | - | PARTIAL |
| mcp-koreid-server | `Tools/mcp-koreid-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |

### F05 — KOREVAULT (9 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| CardTokenVault.Module | `CardTokenVault.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| korevault | `src/korevault` | python | 1 | - | - | Y | Y | Y | - | PARTIAL |
| korevault-ledger | `charts/korevault-ledger` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreVault.CreditReconciliation | `KoreVault.CreditReconciliation` | csharp | 16 | Y | Y | - | Y | Y | Y | COMPLETE |
| KoreVault.Master | `KoreVault.Master` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreVault.Module | `KoreVault.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreVaultDAO.Module | `KoreVaultDAO.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-korevaults-server | `Tools/mcp-korevaults-server` | typescript | 7 | Y | Y | - | Y | Y | - | COMPLETE |
| vault-dashboard | `services/vault-dashboard` | python | 9 | Y | Y | - | Y | Y | - | COMPLETE |

### F06 — KOREROUTER (7 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korerouter-module | `charts/korerouter-module` | python | 1 | Y | Y | - | - | - | - | PARTIAL |
| KoreRouter.Module | `KoreRouter.Module` | csharp | 12 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-korerouter-server | `Tools/mcp-korerouter-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-railsync-server | `Tools/mcp-railsync-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| MessagingRail.Adapters.Module | `MessagingRail.Adapters.Module` | csharp | 15 | Y | Y | Y | - | Y | - | COMPLETE |
| Rails.Module | `Rails.Module` | csharp | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| RailSync.Module | `RailSync.Module` | csharp | 27 | Y | Y | Y | Y | Y | - | COMPLETE |

### F07 — KOREORACLE (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koreoracle-module | `charts/koreoracle-module` | python | 1 | Y | Y | - | - | - | - | PARTIAL |
| KoreOracle.Module | `KoreOracle.Module` | csharp | 7 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-koreoracle-server | `Tools/mcp-koreoracle-server` | typescript | 8 | Y | Y | - | - | Y | Y | COMPLETE |

### F08 — KOREPULSE (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korepulse-module | `charts/korepulse-module` | python | 1 | Y | Y | - | - | - | - | PARTIAL |
| KorePulse.Module | `KorePulse.Module` | csharp | 13 | Y | Y | Y | Y | Y | - | COMPLETE |

### F09 — KOREVALUES (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korevalues-module | `charts/korevalues-module` | python | 1 | Y | Y | - | - | - | - | PARTIAL |
| KoreValues.Module | `KoreValues.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |

### F10 — KOREPAY (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korepay | `services/korepay` | python | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KorePay.Module | `KorePay.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KorePaymentMirror.Module | `KorePaymentMirror.Module` | csharp | 24 | Y | Y | Y | Y | - | - | PARTIAL |
| KorePayX.Module | `KorePayX.Module` | csharp | 3 | Y | Y | Y | Y | - | - | PARTIAL |
| mcp-korepay-server | `Tools/mcp-korepay-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| PayBlockX.Module | `PayBlockX.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |
| PayLocksX.Module | `PayLocksX.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |
| PayLockX | `PayLockX` | typescript | 9 | Y | Y | Y | Y | Y | - | COMPLETE |

### F11 — KOREAUTH (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| CredentialLifecycle.Host | `CredentialLifecycle.Host` | csharp | 3 | Y | Y | - | - | Y | - | COMPLETE |
| KoreNet.Auth | `KoreNet.Auth` | csharp | 8 | Y | - | - | Y | - | - | PARTIAL |
| QuantumHandshake.Module | `QuantumHandshake.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| symbolic-login | `symbolic-login` | javascript | 4 | Y | Y | - | - | - | - | PARTIAL |

### F12 — KOREGOVERNANCE (5 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| governance | `governance` | python | 12 | Y | - | Y | Y | Y | - | COMPLETE |
| governance-dashboard | `services/governance-dashboard` | python | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreNet.Governance | `KoreNet.Governance` | csharp | 24 | Y | - | Y | - | - | - | PARTIAL |
| KoreNet.GovernanceDashboard | `KoreNet.GovernanceDashboard` | csharp | 11 | Y | Y | - | - | - | - | PARTIAL |
| mcp-governance-server | `Tools/mcp-governance-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F13 — KORECOMPLIANCE (6 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| compliance | `compliance` | python | 3 | Y | - | Y | Y | Y | Y | COMPLETE |
| compliance-dashboard | `services/compliance-dashboard` | python | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| event-compliance-monitor | `services/event-compliance-monitor` | python | 16 | Y | Y | - | Y | Y | Y | COMPLETE |
| KoreCompliance.Module | `KoreCompliance.Module` | csharp | 2 | Y | Y | Y | - | - | - | PARTIAL |
| mcp-compliance-mesh-server | `Tools/mcp-compliance-mesh-server` | typescript | 4 | Y | Y | - | Y | Y | - | COMPLETE |
| mcp-compliance-server | `Tools/mcp-compliance-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |

### F14 — KORESTANDARDS (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| iso20022 | `iso20022` | python | 3 | Y | - | Y | Y | Y | - | COMPLETE |
| Kore.ISO20022 | `src/Kore.ISO20022` | csharp | 8 | - | - | Y | Y | Y | - | PARTIAL |
| koreiso | `services/koreiso` | python | 2 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreISO20022.Module | `KoreISO20022.Module` | csharp | 12 | Y | Y | Y | Y | Y | Y | COMPLETE |

### F15 — KOREPOLICY (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ToggleManagement.Module | `ToggleManagement.Module` | csharp | 9 | Y | Y | Y | Y | - | - | PARTIAL |

### F18 — KOREORCHESTRATOR (7 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| CelestialQuantumOrchestrator.Module | `CelestialQuantumOrchestrator.Module` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| DeploymentOrchestrator.Module | `DeploymentOrchestrator.Module` | csharp | 6 | Y | Y | Y | - | - | - | PARTIAL |
| Enterprise.Orchestration.Module | `Enterprise.Orchestration.Module` | csharp | 9 | Y | Y | Y | - | Y | - | COMPLETE |
| KoreOrch.Module | `KoreOrch.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreOrchestrator.Module | `KoreOrchestrator.Module` | csharp | 113 | Y | Y | Y | Y | Y | Y | COMPLETE |
| LIFE.Orchestrator | `LIFE.Orchestrator` | csharp | 8 | Y | Y | Y | Y | - | - | PARTIAL |
| mcp-koreorchestrator-server | `Tools/mcp-koreorchestrator-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F19 — KOREAI (5 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AfricanAI.Engine | `AfricanAI.Engine` | csharp | 2 | Y | Y | - | - | - | - | DUPLICATE |
| AzureAIFoundry.Module | `AzureAIFoundry.Module` | csharp | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| DevinAI.Integration.Module | `DevinAI.Integration.Module` | csharp | 9 | Y | Y | Y | - | Y | - | COMPLETE |
| KoreAI.Integration.Module | `KoreAI.Integration.Module` | csharp | 11 | Y | Y | Y | - | Y | - | COMPLETE |
| NvidiaAIFoundry.Integration.Module | `NvidiaAIFoundry.Integration.Module` | csharp | 6 | Y | Y | Y | - | Y | - | COMPLETE |

### F20 — SENTINEL (26 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNet.Sentinel | `src/KoreNet.Sentinel` | csharp | 11 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreNet.SentinelEnforce | `src/KoreNet.SentinelEnforce` | csharp | 1 | - | Y | - | Y | Y | - | PARTIAL |
| KoreSentinel.Module | `KoreSentinel.Module` | none | 0 | - | Y | - | Y | Y | - | PACKAGING |
| mcp-sentinel-monitor-server | `Tools/mcp-sentinel-monitor-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-sentinel-server | `Tools/mcp-sentinel-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| Sentinel | `Sentinel` | csharp | 304 | Y | Y | Y | Y | Y | Y | COMPLETE |
| sentinel-dashboard | `services/sentinel-dashboard` | python | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| sentinel-krpt-api | `services/sentinel-krpt-api` | csharp | 17 | Y | Y | Y | Y | Y | Y | COMPLETE |
| sentinel-omniview | `services/sentinel-omniview` | csharp | 39 | Y | Y | Y | Y | Y | Y | COMPLETE |
| Sentinel.Core | `Sentinel.Core` | csharp | 84 | Y | - | Y | Y | Y | Y | COMPLETE |
| Sentinel.Escalation.Module | `Sentinel.Escalation.Module` | csharp | 22 | Y | - | Y | - | Y | - | COMPLETE |
| Sentinel.ForceClear | `Sentinel.ForceClear` | csharp | 14 | Y | - | Y | Y | Y | Y | COMPLETE |
| Sentinel.ForceClear.Engine | `Sentinel.ForceClear.Engine` | csharp | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| Sentinel.ForceClear.Service | `Sentinel.ForceClear.Service` | csharp | 2 | Y | Y | Y | Y | Y | - | COMPLETE |
| Sentinel.ForceClear.Smoke | `Sentinel.ForceClear.Smoke` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| Sentinel.Inbound.Module | `Sentinel.Inbound.Module` | csharp | 26 | Y | Y | - | - | Y | - | COMPLETE |
| Sentinel.Inbound.Worker | `Sentinel.Inbound.Worker` | csharp | 5 | Y | Y | Y | Y | Y | - | COMPLETE |
| Sentinel.LedgerFinality | `Sentinel.LedgerFinality` | csharp | 21 | Y | Y | Y | - | Y | - | COMPLETE |
| Sentinel.Module | `Sentinel.Module` | csharp | 36 | Y | Y | Y | Y | Y | Y | COMPLETE |
| Sentinel.Persona.Module | `Sentinel.Persona.Module` | csharp | 9 | Y | Y | - | Y | Y | - | COMPLETE |
| SentinelCLI | `SentinelCLI` | go | 14 | Y | Y | Y | Y | Y | - | COMPLETE |
| SentinelDesktop | `SentinelDesktop` | csharp | 7 | Y | Y | - | - | - | - | PARTIAL |
| SentinelLiveMonitor.Module | `SentinelLiveMonitor.Module` | csharp | 2 | Y | Y | Y | - | Y | - | COMPLETE |
| SentinelMobileApp | `SentinelMobileApp` | csharp | 42 | Y | Y | Y | - | Y | - | COMPLETE |
| SentinelWebApi | `SentinelWebApi` | csharp | 50 | Y | Y | - | - | Y | Y | COMPLETE |
| SentinelWebApp | `SentinelWebApp` | csharp | 33 | Y | Y | - | - | Y | - | COMPLETE |

### F23 — IFICH (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| IFICH.Module | `IFICH.Module` | csharp | 20 | Y | Y | Y | Y | - | - | PARTIAL |

### F24 — AFRA (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AFRA.Module | `AFRA.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |

### F25 — ACB (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ACB.Module | `ACB.Module` | csharp | 7 | Y | Y | - | Y | - | - | PARTIAL |

### F26 — S.A.T.O.S.H.I. (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| EmperorSatoshi.Module | `EmperorSatoshi.Module` | csharp | 3 | Y | Y | Y | - | - | - | PARTIAL |

### F27 — GRU (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| GRU.Module | `GRU.Module` | csharp | 7 | Y | Y | - | Y | - | - | PARTIAL |

### F28 — KOREUP (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koreup | `services/koreup` | python | 2 | - | Y | Y | - | - | - | PARTIAL |

### F31 — UBI (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| UBI.Module | `UBI.Module` | csharp | 7 | Y | Y | - | Y | Y | - | COMPLETE |

### F32 — MEDICAL (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Healthcare.Module | `Healthcare.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |

### F33 — EDUCATION (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Education.Module | `Education.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |
| koreacademy | `services/koreacademy` | python | 45 | Y | Y | - | Y | Y | Y | COMPLETE |

### F34 — PASSPORT (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KorePassport.Module | `KorePassport.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |

### F35 — DIPLOMATIC (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreDiplomat.Module | `KoreDiplomat.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |

### F36 — TREATY (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Treaty.Module | `Treaty.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |

### F37 — DEBT (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| green-bonds | `charts/green-bonds` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |

### F38 — TREASURY (13 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korefx-treasury | `services/korefx-treasury` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |
| KoreNet.TreasuryAssert | `src/KoreNet.TreasuryAssert` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| koretreasury | `services/koretreasury` | python | 13 | Y | Y | Y | Y | Y | - | COMPLETE |
| koretreasury-foundation | `services/koretreasury-foundation` | python | 2 | Y | Y | - | - | - | - | PARTIAL |
| KoreTreasury.Module | `KoreTreasury.Module` | csharp | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-treasury-efficiency-intelligence-server | `Tools/mcp-treasury-efficiency-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-treasury-ops-server | `Tools/mcp-treasury-ops-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| mcp-treasury-os-server | `Tools/mcp-treasury-os-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| treasury-assert | `services/treasury-assert` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| treasury-dashboard | `services/treasury-dashboard` | python | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| treasury-dashboard-build | `treasury-dashboard-build` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| treasury-token-control-plane | `services/treasury-token-control-plane` | python | 7 | Y | Y | - | Y | - | - | PARTIAL |
| Treasury.Module | `Treasury.Module` | csharp | 12 | Y | Y | Y | Y | Y | - | COMPLETE |

### F39 — MONETARY LAYER (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| M1TokenDeployment.Module | `M1TokenDeployment.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |
| Monetary.V2.Evidence | `src/Monetary.V2.Evidence` | csharp | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| MoneySupply.Module | `MoneySupply.Module` | csharp | 9 | Y | Y | Y | Y | - | - | PARTIAL |

### F41 — TOKENIZATION (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| NFT.Module | `NFT.Module` | csharp | 5 | Y | Y | - | - | - | - | PARTIAL |
| Tokenization.Module | `Tokenization.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| TokenLaunch.Module | `TokenLaunch.Module` | csharp | 5 | Y | Y | - | - | - | - | PARTIAL |

### F42 — MINTING (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| FlashMint.Module | `FlashMint.Module` | csharp | 5 | Y | Y | Y | Y | Y | - | COMPLETE |

### F44 — LIQUIDITY (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ExchangeLiquidity.Module | `ExchangeLiquidity.Module` | csharp | 8 | Y | Y | Y | Y | - | - | PARTIAL |
| FlashLoan.Module | `FlashLoan.Module` | csharp | 5 | Y | Y | Y | Y | Y | - | COMPLETE |
| koreliquidity-intel | `services/koreliquidity-intel` | python | 2 | Y | Y | - | - | - | - | PARTIAL |
| Liquidity.Oracle | `src/Liquidity.Oracle` | csharp | 6 | - | Y | Y | - | - | - | PARTIAL |
| Liquidity.Reservations | `src/Liquidity.Reservations` | csharp | 3 | - | Y | - | - | - | - | PARTIAL |
| LiquidityCard.Module | `LiquidityCard.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-flashloan-server | `Tools/mcp-flashloan-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| mcp-liquidity-intelligence-server | `Tools/mcp-liquidity-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |

### F46 — PUBLIC MARKETS (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreDex.Host | `KoreDex.Host` | csharp | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreDex.Module | `KoreDex.Module` | csharp | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreExchange.Module | `KoreExchange.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |

### F47 — TRADING PAIRS (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koretradex-platform | `services/koretradex-platform` | python | 15 | Y | Y | - | Y | Y | - | COMPLETE |
| KoreTradeX.Module | `KoreTradeX.Module` | csharp | 13 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-koretradex-server | `Tools/mcp-koretradex-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |

### F48 — SWAPPING (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AtomicSwap.Module | `AtomicSwap.Module` | csharp | 7 | Y | Y | Y | Y | Y | - | COMPLETE |

### F50 — ORACLES (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| swift-gpi-oracle | `services/swift-gpi-oracle` | python | 2 | Y | Y | - | - | - | Y | PARTIAL |

### F51 — CROSS-CHAIN BRIDGES (12 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| bridge-bsc-polygon | `charts/bridge-bsc-polygon` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| bridge-eth-btc | `charts/bridge-eth-btc` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| bridge-tron-eth | `charts/bridge-tron-eth` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| BridgeDeployment.Module | `BridgeDeployment.Module` | csharp | 5 | Y | Y | - | - | - | - | PARTIAL |
| continental-bridge | `services/continental-bridge` | python | 3 | - | Y | - | Y | - | - | PARTIAL |
| korebridge-federation-signer | `Tools/korebridge-federation-signer` | python | 6 | Y | Y | - | Y | - | Y | PARTIAL |
| korebridge-relayer | `Tools/korebridge-relayer` | python | 9 | Y | Y | - | Y | - | Y | PARTIAL |
| KoreBridge.Module | `KoreBridge.Module` | csharp | 30 | Y | Y | Y | Y | Y | Y | COMPLETE |
| mcp-korebridge-server | `Tools/mcp-korebridge-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| sovereignbridge | `services/sovereignbridge` | python | 3 | Y | Y | Y | Y | - | - | PARTIAL |
| UniversalBridges.Module | `UniversalBridges.Module` | csharp | 6 | Y | Y | - | Y | Y | - | COMPLETE |
| UniversalBridges.Service | `UniversalBridges.Service` | csharp | 2 | Y | Y | - | Y | Y | - | COMPLETE |

### F52 — BLOCK07 (6 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Block07.Module | `Block07.Module` | csharp | 7 | Y | Y | Y | Y | Y | - | COMPLETE |
| Genesis.Reconcile.Service | `Genesis.Reconcile.Service` | csharp | 2 | Y | Y | - | - | Y | - | COMPLETE |
| GenesisBlock07.Module | `GenesisBlock07.Module` | csharp | 7 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreNet.Genesis | `src/KoreNet.Genesis` | csharp | 7 | - | - | - | Y | Y | - | PARTIAL |
| KoreNet.JPM.Genesis.Module | `KoreNet.JPM.Genesis.Module` | csharp | 23 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-genesis-server | `Tools/mcp-genesis-server` | typescript | 5 | - | Y | - | Y | Y | Y | PARTIAL |

### F55 — LEDGER SYNCHRONIZATION (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| balkc-ledger | `charts/balkc-ledger` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| Fabric.LedgerApi | `Fabric.LedgerApi` | csharp | 7 | Y | Y | - | - | Y | - | COMPLETE |
| korebank-ledger | `services/korebank-ledger` | python | 9 | Y | Y | - | Y | Y | - | COMPLETE |
| KoreLedger.Module | `KoreLedger.Module` | csharp | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreNet.Ledger.Core | `KoreNet.Ledger.Core` | csharp | 29 | Y | Y | - | - | Y | - | COMPLETE |
| KoreNet.LedgerTruth | `src/KoreNet.LedgerTruth` | csharp | 1 | - | Y | Y | - | Y | - | PARTIAL |
| ledger-dashboard | `services/ledger-dashboard` | python | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-ledger-server | `Tools/mcp-ledger-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |

### F57 — UETR (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| uetr-event-reader | `services/uetr-event-reader` | python | 2 | - | Y | - | - | - | - | PARTIAL |

### F58 — UV VERIFICATION (5 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNet.Verification | `src/KoreNet.Verification` | csharp | 9 | - | - | - | Y | Y | - | PARTIAL |
| mcp-verification-server | `Tools/mcp-verification-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| satellite-verification | `charts/satellite-verification` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| verification-portal | `services/verification-portal` | python | 12 | Y | Y | - | Y | Y | - | COMPLETE |
| Verify.Service | `Verify.Service` | javascript | 2 | Y | Y | Y | Y | Y | - | COMPLETE |

### F59 — BANK INTEGRATION (25 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| bank-acceptance-factory | `bank-acceptance-factory` | javascript | 2 | - | Y | - | Y | - | Y | PARTIAL |
| bank-agent-node | `services/bank-agent-node` | python | 11 | Y | Y | - | Y | - | - | PARTIAL |
| bank-core-gateway | `services/bank-core-gateway` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| bank-dashboard | `services/bank-dashboard` | python | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| bank-korenet-deployment | `bank-korenet-deployment` | python | 1 | Y | Y | - | Y | - | Y | PARTIAL |
| bank-node | `services/bank-node` | python | 7 | Y | Y | - | Y | Y | - | COMPLETE |
| bank-proxy | `services/bank-proxy` | python | 2 | - | Y | - | - | - | - | PARTIAL |
| BankAcceptance.Module | `BankAcceptance.Module` | csharp | 1 | - | Y | - | - | Y | - | PARTIAL |
| banking | `banking` | python | 6 | Y | - | Y | Y | Y | - | COMPLETE |
| banking-portal | `services/banking-portal` | python | 37 | Y | Y | Y | Y | Y | - | COMPLETE |
| Banking.Module | `Banking.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| BankOnboarding.Module | `BankOnboarding.Module` | csharp | 3 | Y | Y | - | - | Y | - | COMPLETE |
| Banks.Module | `Banks.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| elite-bank | `services/elite-bank` | python | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| EmiratesIslamicBank.Module | `EmiratesIslamicBank.Module` | csharp | 9 | Y | Y | - | - | - | Y | PARTIAL |
| fnb-bank-node | `services/fnb-bank-node` | python | 3 | Y | Y | - | - | Y | - | COMPLETE |
| GBCC.PerBankAutomation.Module | `GBCC.PerBankAutomation.Module` | csharp | 2 | Y | Y | - | - | Y | - | COMPLETE |
| InternationalReceptors.Module | `InternationalReceptors.Module` | csharp | 11 | Y | Y | - | - | Y | - | COMPLETE |
| JPM.Module | `JPM.Module` | csharp | 11 | Y | Y | - | - | Y | - | COMPLETE |
| JPMPrimevalSource.Module | `JPMPrimevalSource.Module` | csharp | 17 | Y | Y | - | - | Y | - | COMPLETE |
| korenet-bank-overlay | `charts/korenet-bank-overlay` | none | 0 | - | - | Y | - | - | - | PACKAGING |
| KoreNet.JPM.Totality | `KoreNet.JPM.Totality` | csharp | 62 | Y | Y | Y | - | Y | Y | COMPLETE |
| mcp-bank-server | `Tools/mcp-bank-server` | typescript | 3 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-corebanking-server | `Tools/mcp-corebanking-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| morrisonbank | `services/morrisonbank` | python | 7 | Y | Y | Y | Y | Y | Y | COMPLETE |

### F60 — PAYMENT RAILS (16 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| FastPass.Module | `FastPass.Module` | csharp | 7 | Y | Y | Y | Y | - | - | PARTIAL |
| KoreNet.SAPaymentVisibility.Module | `KoreNet.SAPaymentVisibility.Module` | csharp | 22 | Y | Y | - | - | Y | - | COMPLETE |
| KoreSwiftNet.Module | `KoreSwiftNet.Module` | csharp | 17 | Y | Y | Y | Y | Y | - | COMPLETE |
| local-manual-payment | `local-manual-payment` | javascript | 2 | Y | Y | - | - | - | Y | PARTIAL |
| mcp-payments-server | `Tools/mcp-payments-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| OnOffRamp.Module | `OnOffRamp.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| payment | `services/payment` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| payment-confirmation-fabric | `services/payment-confirmation-fabric` | python | 55 | Y | Y | Y | Y | Y | - | COMPLETE |
| payment-confirmation-reconciler | `services/payment-confirmation-reconciler` | python | 35 | Y | Y | - | Y | Y | - | COMPLETE |
| payment-processor | `charts/payment-processor` | none | 0 | - | - | Y | - | - | - | PACKAGING |
| PaymentConfirmationFabric.Module | `PaymentConfirmationFabric.Module` | csharp | 1 | - | Y | Y | - | Y | - | PARTIAL |
| PaymentDiagnostics.Module | `PaymentDiagnostics.Module` | csharp | 4 | Y | Y | Y | Y | - | - | PARTIAL |
| PaymentFinality.Module | `PaymentFinality.Module` | csharp | 28 | Y | - | Y | - | - | - | PARTIAL |
| PaymentReconciliation.Module | `PaymentReconciliation.Module` | python | 25 | Y | Y | Y | Y | Y | Y | COMPLETE |
| RTGSConnector.Module | `RTGSConnector.Module` | csharp | 13 | Y | Y | Y | - | Y | - | COMPLETE |
| SwiftGateway.Module | `SwiftGateway.Module` | csharp | 2 | Y | Y | Y | Y | Y | - | COMPLETE |

### F62 — SWIFT CONNECTIVITY (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| swift-dashboard | `services/swift-dashboard` | python | 6 | Y | Y | - | Y | Y | - | COMPLETE |

### F63 — CLEARING (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| SettlementClearing.Module | `SettlementClearing.Module` | csharp | 10 | Y | Y | - | - | - | - | PARTIAL |

### F64 — SETTLEMENT (19 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AtomicSettlement.Module | `AtomicSettlement.Module` | csharp | 6 | Y | Y | Y | - | - | - | PARTIAL |
| escrow-contracts | `charts/escrow-contracts` | none | 0 | - | - | Y | - | - | - | PACKAGING |
| escrow-mirror-sync | `services/escrow-mirror-sync` | javascript | 1 | - | Y | Y | - | - | - | PARTIAL |
| escrow-webhook | `services/escrow-webhook` | python | 4 | Y | Y | - | Y | Y | - | COMPLETE |
| Escrow.Module | `Escrow.Module` | csharp | 27 | Y | Y | Y | Y | Y | - | COMPLETE |
| EscrowWebhook.Module | `EscrowWebhook.Module` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| ITT-Transmission-Settlement-Escrow | `ITT-Transmission-Settlement-Escrow` | python | 11 | Y | - | Y | - | - | Y | PARTIAL |
| KoreSettlement | `KoreSettlement` | python | 3 | Y | - | Y | Y | Y | - | COMPLETE |
| KoreSettlement.Module | `KoreSettlement.Module` | csharp | 18 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-atomic-settlement-server | `Tools/mcp-atomic-settlement-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| mcp-escrow-smart-contracts-server | `Tools/mcp-escrow-smart-contracts-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| mcp-settlement-intelligence-server | `Tools/mcp-settlement-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-settlement-risk-intelligence-server | `Tools/mcp-settlement-risk-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-settlement-server | `Tools/mcp-settlement-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| Settlement.RoutePlanner | `src/Settlement.RoutePlanner` | csharp | 7 | - | Y | - | - | - | - | PARTIAL |
| Settlement.StateMachine | `src/Settlement.StateMachine` | csharp | 6 | - | Y | - | - | - | - | PARTIAL |
| settlements-dashboard | `services/settlements-dashboard` | python | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| SovereignEscrow.Module | `SovereignEscrow.Module` | csharp | 7 | Y | Y | - | - | - | - | PARTIAL |
| unified_settlement | `unified_settlement` | python | 16 | Y | - | - | Y | - | Y | PARTIAL |

### F65 — RECONCILIATION (5 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreReconcile.Module | `KoreReconcile.Module` | csharp | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreReconcile.Services | `KoreReconcile.Services` | csharp | 16 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-reconciliation-server | `Tools/mcp-reconciliation-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| reconciliation-cron | `charts/reconciliation-cron` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| Reconciliation.Engine | `src/Reconciliation.Engine` | csharp | 6 | - | Y | - | - | - | - | PARTIAL |

### F66 — RESERVE MANAGEMENT (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| NostroManagement.Module | `NostroManagement.Module` | csharp | 9 | Y | Y | - | - | - | - | PARTIAL |

### F67 — COLLATERAL (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korecollateral | `services/korecollateral` | python | 10 | Y | Y | - | Y | - | - | PARTIAL |

### F69 — SSI / VERIFIABLE CREDENTIALS (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNet.CrossIntegration | `KoreNet.CrossIntegration` | csharp | 3 | Y | Y | - | - | - | - | PARTIAL |

### F70 — SECURITY (5 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreAegis.Module | `KoreAegis.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |
| KoreGuard.Module | `KoreGuard.Module` | csharp | 17 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreQuantum.Module | `KoreQuantum.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreQuantum.Security | `KoreQuantum.Security` | csharp | 2 | Y | Y | - | - | Y | - | COMPLETE |
| security | `charts/security` | none | 0 | - | - | Y | Y | Y | - | PACKAGING |

### F71 — IDENTITY SECURITY (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreRecognition.Module | `KoreRecognition.Module` | csharp | 3 | Y | Y | - | Y | Y | - | COMPLETE |
| KoreVeritas.Module | `KoreVeritas.Module` | csharp | 6 | Y | Y | Y | Y | - | - | PARTIAL |

### F72 — KEY MANAGEMENT (10 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNet.Tools.LickSigner | `KoreNet.Tools.LickSigner` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| KoreSafe.Module | `KoreSafe.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| lick-dashboard | `services/lick-dashboard` | python | 8 | Y | Y | - | Y | Y | - | COMPLETE |
| lick-module | `charts/lick-module` | python | 1 | Y | Y | - | - | Y | - | COMPLETE |
| LICK.Module | `LICK.Module` | csharp | 29 | Y | Y | Y | Y | Y | - | COMPLETE |
| LICKCLI | `LICKCLI` | csharp | 2 | Y | Y | Y | Y | Y | - | COMPLETE |
| LICKSovereign.Module | `LICKSovereign.Module` | csharp | 15 | Y | Y | Y | Y | Y | Y | COMPLETE |
| mcp-lickdashboard-server | `Tools/mcp-lickdashboard-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| TestLickSignature | `TestLickSignature` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| universal_lick | `universal_lick` | javascript | 4 | Y | - | Y | Y | - | - | PARTIAL |

### F74 — POST-QUANTUM SECURITY (6 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreNet.QuantumV13 | `KoreNet.QuantumV13` | typescript | 13 | Y | Y | - | - | Y | Y | COMPLETE |
| mcp-quantum-v13-server | `Tools/mcp-quantum-v13-server` | typescript | 2 | - | Y | Y | - | Y | - | PARTIAL |
| quantum-v13-router | `services/quantum-v13-router` | python | 4 | Y | - | Y | Y | - | - | PARTIAL |
| quantum-v13-router | `charts/quantum-v13-router` | none | 0 | - | - | Y | Y | - | - | PACKAGING |
| QuantumSovereignLauncher | `QuantumSovereignLauncher` | python | 13 | Y | Y | - | - | - | - | PARTIAL |
| SatelliteMesh.Module | `SatelliteMesh.Module` | csharp | 5 | Y | Y | Y | Y | - | - | PARTIAL |

### F76 — OBSERVABILITY (10 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| autoheal-monitoring | `charts/autoheal-monitoring` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| KorePerformance.Benchmarking | `KorePerformance.Benchmarking` | csharp | 4 | Y | Y | - | - | Y | - | COMPLETE |
| KorePerformance.Monitoring | `KorePerformance.Monitoring` | csharp | 2 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-omniview-server | `Tools/mcp-omniview-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| monitoring | `charts/monitoring` | python | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| Monitoring.Module | `Monitoring.Module` | csharp | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| OmniView | `OmniView` | csharp | 40 | Y | Y | Y | Y | Y | Y | DUPLICATE |
| omniview | `services/omniview` | csharp | 69 | Y | Y | Y | Y | Y | Y | DUPLICATE |
| OmniView.Module | `OmniView.Module` | csharp | 32 | Y | Y | Y | Y | Y | - | COMPLETE |
| prometheus | `charts/prometheus` | csharp | 2 | Y | Y | Y | Y | Y | - | COMPLETE |

### F77 — SRE (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| koredoctor | `cmd/koredoctor` | go | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| koredoctor-module | `charts/koredoctor-module` | python | 1 | Y | Y | - | - | - | - | PARTIAL |
| KoreDoctor.Module | `KoreDoctor.Module` | csharp | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| Watchdog.Module | `Watchdog.Module` | csharp | 12 | Y | Y | Y | Y | Y | - | COMPLETE |

### F78 — DISASTER RECOVERY (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| DeadManSwitch.Module | `DeadManSwitch.Module` | csharp | 8 | Y | Y | - | - | - | - | PARTIAL |

### F79 — AI GOVERNANCE (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| agents | `agents` | python | 3 | Y | - | Y | Y | Y | - | COMPLETE |
| build-stage-agent | `build-stage-agent` | python | 4 | - | Y | - | - | - | - | PARTIAL |
| fnb-agent-node | `services/fnb-agent-node` | python | 22 | Y | Y | - | - | Y | Y | COMPLETE |
| mcp-workiq-copilot-server | `Tools/mcp-workiq-copilot-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |

### F80 — B.R.Y.A.N. (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| BRYAN.Module | `BRYAN.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |

### F81 — L.A.U.R.A. (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ALIE.Module | `ALIE.Module` | csharp | 40 | Y | Y | Y | Y | Y | - | COMPLETE |
| LAURA.Module | `LAURA.Module` | csharp | 7 | Y | Y | Y | Y | - | - | PARTIAL |

### F82 — L.I.F.E. (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| life-os | `services/life-os` | python | 7 | Y | Y | - | Y | Y | - | COMPLETE |
| mcp-life-os-server | `Tools/mcp-life-os-server` | typescript | 4 | Y | Y | - | Y | - | - | PARTIAL |

### F83 — CIVILIZATION SERVICES (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| ApiKoreMesh.Module | `ApiKoreMesh.Module` | csharp | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| GlobalMesh.Dashboard | `GlobalMesh.Dashboard` | typescript | 4 | Y | Y | Y | Y | Y | Y | COMPLETE |
| GlobalMesh.Module | `GlobalMesh.Module` | csharp | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreMesh.Module | `KoreMesh.Module` | csharp | 11 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreNext.Module | `KoreNext.Module` | csharp | 5 | Y | Y | Y | Y | - | - | PARTIAL |
| korenow | `src/korenow` | javascript | 1 | - | Y | Y | Y | Y | - | PARTIAL |
| KoreNow.Module | `KoreNow.Module` | csharp | 31 | Y | Y | Y | Y | Y | Y | COMPLETE |
| koreone-chip | `services/koreone-chip` | python | 15 | Y | Y | - | Y | - | Y | PARTIAL |

### F84 — GOVERNMENT / SOVEREIGN SERVICES (8 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| GSSC.Module | `GSSC.Module` | csharp | 35 | Y | Y | Y | Y | Y | - | COMPLETE |
| KCSA.Module | `KCSA.Module` | csharp | 6 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreNet.Sovereign | `src/KoreNet.Sovereign` | csharp | 10 | - | - | Y | Y | Y | - | PARTIAL |
| KoreNet.Sovereign.Core | `KoreNet.Sovereign.Core` | csharp | 19 | Y | Y | - | Y | Y | - | COMPLETE |
| mcp-sovereign-gateway-server | `Tools/mcp-sovereign-gateway-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| mcp-sovereign-signing-server | `Tools/mcp-sovereign-signing-server` | typescript | 7 | Y | Y | - | - | Y | Y | COMPLETE |
| SovereignDomains.Module | `SovereignDomains.Module` | csharp | 11 | Y | Y | - | - | - | - | PARTIAL |
| SovereignGlobal.Module | `SovereignGlobal.Module` | csharp | 6 | Y | Y | - | Y | - | - | PARTIAL |

### F85 — INTERNATIONAL RELATIONS (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Sahara.Module | `Sahara.Module` | csharp | 3 | Y | Y | Y | Y | - | - | PARTIAL |
| USA.Module | `USA.Module` | csharp | 5 | Y | Y | - | - | - | - | PARTIAL |

### F86 — BANKING PARTNERS (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Binance.Module | `Binance.Module` | csharp | 5 | Y | Y | Y | Y | Y | - | COMPLETE |
| Kraken.Module | `Kraken.Module` | csharp | 5 | Y | Y | Y | Y | - | - | PARTIAL |
| OKX.Module | `OKX.Module` | csharp | 5 | Y | Y | - | - | - | - | PARTIAL |

### F87 — CENTRAL-BANK INTERFACES (5 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| gbcc-dashboard | `services/gbcc-dashboard` | python | 8 | Y | Y | - | Y | Y | - | COMPLETE |
| GBCC.Module | `GBCC.Module` | csharp | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| GBCC.TransactionFlow | `GBCC.TransactionFlow` | csharp | 18 | Y | Y | Y | Y | Y | - | COMPLETE |
| mcp-gbcc-server | `Tools/mcp-gbcc-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| RegulatoryGateway.Module | `RegulatoryGateway.Module` | csharp | 3 | Y | Y | - | - | Y | - | COMPLETE |

### F88 — INSTITUTIONAL PARTNERS (1 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KESF.Module | `KESF.Module` | csharp | 5 | Y | Y | Y | Y | - | - | PARTIAL |

### F89 — DEVELOPER PLATFORM (88 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| alchemy-node-gateway | `Tools/alchemy-node-gateway` | typescript | 1 | - | Y | Y | Y | - | - | PARTIAL |
| benjii-controlplane | `Tools/benjii-controlplane` | typescript | 95 | Y | Y | - | Y | Y | Y | COMPLETE |
| clients | `clients` | csharp | 26 | Y | Y | Y | Y | Y | Y | COMPLETE |
| jwt-issuance-service | `Tools/jwt-issuance-service` | typescript | 8 | Y | Y | - | Y | - | Y | PARTIAL |
| kcm1-trading | `clients/kcm1-trading` | javascript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| kore-library-mcp-server | `Tools/kore-library-mcp-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| KoreNet.TestClient | `src/KoreNet.TestClient` | csharp | 1 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-access-intelligence-server | `Tools/mcp-access-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-aml-intelligence-server | `Tools/mcp-aml-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-api-contract-intelligence-server | `Tools/mcp-api-contract-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-bob-server | `Tools/mcp-bob-server` | typescript | 7 | - | Y | - | - | Y | - | PARTIAL |
| mcp-capacity-intelligence-server | `Tools/mcp-capacity-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-carbon-intelligence-server | `Tools/mcp-carbon-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-churn-intelligence-server | `Tools/mcp-churn-intelligence-server` | typescript | 2 | - | Y | - | Y | - | - | PARTIAL |
| mcp-collective-intelligence-server | `Tools/mcp-collective-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-config-drift-intelligence-server | `Tools/mcp-config-drift-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-control-plane-server | `Tools/mcp-control-plane-server` | typescript | 9 | Y | Y | - | - | - | - | PARTIAL |
| mcp-coordinator-server | `Tools/mcp-coordinator-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-corridor-intelligence-server | `Tools/mcp-corridor-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-counterparty-intelligence-server | `Tools/mcp-counterparty-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-cx-intelligence-server | `Tools/mcp-cx-intelligence-server` | typescript | 2 | - | Y | - | Y | - | - | PARTIAL |
| mcp-data-quality-intelligence-server | `Tools/mcp-data-quality-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-delivery-intelligence-server | `Tools/mcp-delivery-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-devin-server | `Tools/mcp-devin-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-dr-intelligence-server | `Tools/mcp-dr-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-dream-server | `Tools/mcp-dream-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-economic-brain-server | `Tools/mcp-economic-brain-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-enterprise-kg-server | `Tools/mcp-enterprise-kg-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-enterprise-operations-server | `Tools/mcp-enterprise-operations-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-eventbus-server | `Tools/mcp-eventbus-server` | typescript | 8 | Y | Y | - | - | - | - | PARTIAL |
| mcp-eventgrid-server | `Tools/mcp-eventgrid-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-fabric-proxy-server | `Tools/mcp-fabric-proxy-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-finops-intelligence-server | `Tools/mcp-finops-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-forex-server | `Tools/mcp-forex-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-foundry-toolkit-server | `Tools/mcp-foundry-toolkit-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-fraud-intelligence-server | `Tools/mcp-fraud-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-fundstracker-server | `Tools/mcp-fundstracker-server` | typescript | 4 | Y | Y | - | - | - | Y | PARTIAL |
| mcp-github-server | `Tools/mcp-github-server` | typescript | 7 | Y | Y | - | - | Y | - | COMPLETE |
| mcp-golive-server | `Tools/mcp-golive-server` | typescript | 6 | Y | Y | - | - | - | Y | PARTIAL |
| mcp-graph-server | `Tools/mcp-graph-server` | typescript | 12 | Y | Y | Y | - | - | - | PARTIAL |
| mcp-incident-pattern-intelligence-server | `Tools/mcp-incident-pattern-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-intent-server | `Tools/mcp-intent-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-knowledge-graph-server | `Tools/mcp-knowledge-graph-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-koreaudit-server | `Tools/mcp-koreaudit-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-korehq-server | `Tools/mcp-korehq-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-korenet-server | `Tools/mcp-korenet-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-koreops-server | `Tools/mcp-koreops-server` | typescript | 7 | Y | Y | - | - | - | - | PARTIAL |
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
| mcp-presence-server | `Tools/mcp-presence-server` | typescript | 3 | - | Y | - | - | Y | Y | PARTIAL |
| mcp-recon-intelligence-server | `Tools/mcp-recon-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-redis-server | `Tools/mcp-redis-server` | typescript | 4 | Y | Y | - | - | - | - | PARTIAL |
| mcp-regreporting-intelligence-server | `Tools/mcp-regreporting-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-release-intelligence-server | `Tools/mcp-release-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-residency-intelligence-server | `Tools/mcp-residency-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-resilience-intelligence-server | `Tools/mcp-resilience-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-sanctions-intelligence-server | `Tools/mcp-sanctions-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-secrets-intelligence-server | `Tools/mcp-secrets-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-self-healing-server | `Tools/mcp-self-healing-server` | typescript | 6 | Y | Y | - | Y | Y | Y | COMPLETE |
| mcp-servicebus-server | `Tools/mcp-servicebus-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-simulation-server | `Tools/mcp-simulation-server` | typescript | 6 | Y | Y | - | - | Y | Y | COMPLETE |
| mcp-skills-server | `Tools/mcp-skills-server` | typescript | 2 | - | Y | - | Y | - | - | PARTIAL |
| mcp-slo-intelligence-server | `Tools/mcp-slo-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-software-factory-server | `Tools/mcp-software-factory-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-sql-server | `Tools/mcp-sql-server` | typescript | 2 | - | Y | - | - | Y | - | PARTIAL |
| mcp-stablecoin-server | `Tools/mcp-stablecoin-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-suite-products-server | `Tools/mcp-suite-products-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-supplychain-intelligence-server | `Tools/mcp-supplychain-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-surveillance-intelligence-server | `Tools/mcp-surveillance-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-testing-server | `Tools/mcp-testing-server` | typescript | 2 | - | Y | - | Y | - | - | PARTIAL |
| mcp-ull-server | `Tools/mcp-ull-server` | typescript | 2 | - | Y | - | - | - | - | PARTIAL |
| mcp-vectormesh-server | `Tools/mcp-vectormesh-server` | typescript | 5 | Y | Y | - | Y | Y | - | COMPLETE |
| mcp-vendor-intelligence-server | `Tools/mcp-vendor-intelligence-server` | typescript | 2 | - | Y | - | Y | Y | - | PARTIAL |
| mcp-workiq-onedrive-server | `Tools/mcp-workiq-onedrive-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| mcp-workiq-sharepoint-server | `Tools/mcp-workiq-sharepoint-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| mcp-workiq-teams-server | `Tools/mcp-workiq-teams-server` | typescript | 3 | - | Y | - | - | Y | - | PARTIAL |
| mssql-migration | `Tools/mssql-migration` | typescript | 15 | Y | Y | - | - | Y | Y | COMPLETE |
| runbook-executor | `Tools/runbook-executor` | typescript | 507 | Y | Y | Y | Y | Y | Y | COMPLETE |
| Tools | `Tools` | typescript | 1062 | Y | Y | Y | Y | Y | Y | COMPLETE |
| whitepapers-site | `Tools/whitepapers-site` | python | 1 | - | Y | Y | - | - | - | PARTIAL |

### F90 — API / SDK (12 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| api | `api` | python | 76 | Y | Y | - | - | - | - | PARTIAL |
| api-gateway | `charts/api-gateway` | none | 0 | - | - | Y | Y | Y | - | PACKAGING |
| business-suite-api | `services/business-suite-api` | python | 2 | Y | Y | - | Y | Y | Y | COMPLETE |
| ExecuteCapitecCreditLine | `ExecuteCapitecCreditLine` | csharp | 2 | Y | Y | - | - | - | - | PARTIAL |
| Explorer.ApiGateway | `src/Explorer.ApiGateway` | csharp | 2 | - | Y | - | - | - | - | PARTIAL |
| korenet-api | `charts/korenet-api` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreNet.Correspondent.Api | `src/KoreNet.Correspondent.Api` | csharp | 8 | - | - | - | Y | - | - | PARTIAL |
| mt910-force-api | `services/mt910-force-api` | python | 2 | Y | Y | - | - | Y | - | COMPLETE |
| simple-validator-api | `simple-validator-api` | python | 2 | Y | Y | - | - | - | - | PARTIAL |
| simple-validator-api-production | `simple-validator-api-production` | python | 2 | Y | Y | - | - | - | - | PARTIAL |
| swagger-static | `swagger-static` | python | 3 | Y | Y | - | - | - | - | PARTIAL |
| v13api | `v13api` | python | 9 | Y | Y | Y | - | Y | - | COMPLETE |

### F91 — DATA PLATFORM (9 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| Common.Fabric | `Common.Fabric` | csharp | 694 | Y | Y | Y | Y | Y | Y | COMPLETE |
| database | `services/database` | python | 7 | Y | Y | Y | Y | Y | - | COMPLETE |
| database | `charts/database` | none | 0 | - | - | Y | Y | Y | - | PACKAGING |
| fabric-data | `charts/fabric-data` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| Fabric.Data | `Fabric.Data` | csharp | 397 | Y | Y | Y | Y | Y | - | COMPLETE |
| Fabric.Host | `Fabric.Host` | none | 0 | - | - | Y | Y | Y | - | UNKNOWN |
| FinancialDataProviders.Module | `FinancialDataProviders.Module` | csharp | 17 | Y | Y | Y | Y | - | - | PARTIAL |
| KoreWorkflow.Fabric.Module | `KoreWorkflow.Fabric.Module` | csharp | 30 | Y | Y | - | - | Y | Y | COMPLETE |
| MicrosoftFabric.Integration.Module | `MicrosoftFabric.Integration.Module` | csharp | 10 | Y | Y | Y | - | Y | - | COMPLETE |

### F92 — EVENT PLATFORM (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| AzureEventGrid.Integration.Module | `AzureEventGrid.Integration.Module` | csharp | 8 | Y | Y | Y | - | Y | - | COMPLETE |
| SignalR.Integration.Module | `SignalR.Integration.Module` | csharp | 8 | Y | Y | Y | - | Y | - | COMPLETE |

### F93 — WORKFLOW PLATFORM (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreApprovals.Module | `KoreApprovals.Module` | csharp | 2 | Y | Y | Y | - | - | - | PARTIAL |
| runbooks | `runbooks` | python | 19 | - | - | Y | Y | Y | - | PARTIAL |
| workflow-job | `charts/workflow-job` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |

### F94 — ADMINISTRATION (37 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| admin-portal | `services/admin-portal` | python | 15 | Y | Y | Y | Y | Y | - | DUPLICATE |
| AdminPortal | `AdminPortal` | typescript | 42 | Y | Y | Y | - | Y | - | DUPLICATE |
| africa-dashboard | `services/africa-dashboard` | python | 2 | Y | Y | Y | Y | Y | - | COMPLETE |
| africa-dashboard | `charts/africa-dashboard` | python | 1 | Y | Y | Y | Y | Y | - | COMPLETE |
| aile-dashboard | `services/aile-dashboard` | python | 9 | Y | Y | - | Y | Y | - | COMPLETE |
| auth-dashboard | `services/auth-dashboard` | python | 8 | Y | Y | - | Y | Y | - | COMPLETE |
| benjii-dashboard | `services/benjii-dashboard` | python | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| business-suite-portal | `services/business-suite-portal` | python | 5 | Y | Y | Y | Y | Y | - | COMPLETE |
| card-pairing-portal | `portals/card-pairing-portal` | typescript | 6 | - | Y | Y | Y | Y | - | PARTIAL |
| CardManagementPortal.Module | `CardManagementPortal.Module` | csharp | 29 | Y | Y | - | - | Y | - | COMPLETE |
| cards-portal | `portals/cards-portal` | typescript | 7 | - | Y | Y | Y | Y | - | PARTIAL |
| command-dashboard | `services/command-dashboard` | python | 48 | Y | Y | Y | Y | Y | Y | COMPLETE |
| crm-portal | `services/crm-portal` | python | 59 | Y | Y | Y | Y | Y | - | COMPLETE |
| customer-portal | `services/customer-portal` | python | 11 | Y | Y | Y | Y | Y | - | COMPLETE |
| dashboards | `dashboards` | javascript | 4 | Y | Y | Y | Y | Y | - | COMPLETE |
| dex-dashboard | `services/dex-dashboard` | python | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| exchange-dashboard | `services/exchange-dashboard` | python | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| gadget-portal | `services/gadget-portal` | typescript | 17 | Y | Y | Y | Y | Y | Y | COMPLETE |
| grafana-dashboard | `charts/grafana-dashboard` | python | 1 | Y | Y | Y | Y | - | - | PARTIAL |
| irr-dashboard | `services/irr-dashboard` | python | 8 | Y | Y | - | Y | Y | - | COMPLETE |
| itt-dashboard | `itt-dashboard` | python | 3 | Y | Y | Y | Y | Y | - | COMPLETE |
| kip-dashboard | `services/kip-dashboard` | python | 8 | Y | Y | - | Y | Y | - | COMPLETE |
| korehq-dashboard | `apps/korehq-dashboard` | python | 1 | - | Y | Y | Y | - | - | PARTIAL |
| KoreNet.Ops.Dashboard | `src/KoreNet.Ops.Dashboard` | csharp | 6 | - | Y | - | - | - | - | PARTIAL |
| korenet_portal | `korenet_portal` | python | 48 | Y | Y | Y | Y | Y | Y | COMPLETE |
| live-transaction-dashboard | `live-transaction-dashboard` | python | 1 | - | Y | - | - | - | - | PARTIAL |
| ncd-portal | `services/ncd-portal` | python | 33 | Y | Y | Y | Y | Y | - | COMPLETE |
| OmegaOmega.KoreNet.PortalModule | `OmegaOmega.KoreNet.PortalModule` | csharp | 67 | Y | Y | Y | Y | Y | - | COMPLETE |
| onboarding-portal | `services/onboarding-portal` | python | 8 | Y | Y | Y | Y | Y | - | COMPLETE |
| one-dashboard | `services/one-dashboard` | python | 11 | Y | Y | Y | Y | Y | - | COMPLETE |
| overdraft-dashboard | `services/overdraft-dashboard` | python | 9 | Y | Y | - | Y | Y | - | COMPLETE |
| portals | `portals` | typescript | 14 | Y | Y | Y | Y | Y | - | COMPLETE |
| quest-dashboard | `services/quest-dashboard` | python | 7 | - | - | Y | - | - | - | PARTIAL |
| signing-portal | `services/signing-portal` | python | 5 | Y | - | - | Y | - | - | PARTIAL |
| superadmin-dashboard | `services/superadmin-dashboard` | python | 13 | Y | Y | Y | Y | Y | - | COMPLETE |
| user-portal | `user-portal` | javascript | 11 | Y | Y | - | - | - | Y | PARTIAL |
| wise-portal | `services/wise-portal` | python | 12 | Y | Y | Y | Y | Y | - | COMPLETE |

### F95 — REPORTING (2 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| kip | `kip` | csharp | 5 | Y | Y | - | - | - | - | PARTIAL |
| KoreAudit.Module | `KoreAudit.Module` | csharp | 12 | Y | Y | Y | Y | Y | - | COMPLETE |

### F96 — LEGAL / CONTRACT MANAGEMENT (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| SmartContractDeployment.Module | `SmartContractDeployment.Module` | csharp | 5 | Y | Y | Y | Y | - | - | PARTIAL |
| SmartContracts.Module | `SmartContracts.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |
| UCC.Module | `UCC.Module` | csharp | 11 | Y | Y | - | - | Y | - | COMPLETE |

### F98 — RISK MANAGEMENT (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| InspectorGadget.Module | `InspectorGadget.Module` | csharp | 26 | Y | Y | Y | Y | Y | - | COMPLETE |
| InspectorGadget.Web | `InspectorGadget.Web` | typescript | 27 | Y | Y | - | - | Y | - | COMPLETE |
| Quest.Module | `Quest.Module` | csharp | 11 | Y | Y | Y | Y | Y | - | COMPLETE |

### F99 — AML / CFT / SANCTIONS (3 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| korekyc | `apps/korekyc` | typescript | 10 | Y | Y | - | - | - | Y | PARTIAL |
| korekyc-register-sync | `services/korekyc-register-sync` | python | 3 | Y | Y | - | - | - | - | PARTIAL |
| SniffSniff.Module | `SniffSniff.Module` | csharp | 9 | Y | Y | Y | Y | Y | - | COMPLETE |

### F100 — PROGRAMME GOVERNANCE (4 applications)

| Component | Path | Lang | Src | Tests | Docker | Helm | K8s | CI | README | Status |
|---|---|---|---|---|---|---|---|---|---|---|
| KoreOps.Module | `KoreOps.Module` | csharp | 10 | Y | Y | Y | Y | Y | - | COMPLETE |
| KoreOps.PNR.Module | `KoreOps.PNR.Module` | csharp | 37 | Y | - | - | Y | Y | - | COMPLETE |
| KoreOps.PNR.StandaloneHost | `KoreOps.PNR.StandaloneHost` | csharp | 2 | Y | Y | - | - | Y | - | COMPLETE |
| KORS.GoLive.Module | `KORS.GoLive.Module` | csharp | 40 | Y | Y | - | Y | Y | - | COMPLETE |
