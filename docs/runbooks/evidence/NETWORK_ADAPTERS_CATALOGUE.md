# Network Adapters Catalogue — RB-MASTER-SOVEREIGN-FULL-STACK-V1

> Canonical network/messaging adapters. correlationId on every probe.

| Adapter Module | Plane | Purpose | Repo location | Health |
|---|---|---|---|---|
| ApiKoreMesh.Module | mesh | Mesh transport / service discovery | `ApiKoreMesh.Module` | |
| SwiftGateway.Module | swift | SWIFT MT/MX gateway | `SwiftGateway.Module` | |
| KoreISO20022.Module | iso20022 | ISO 20022 pacs/camt/pain | `KoreISO20022.Module` | |
| KoreBridge.Module | bridge | Cross-rail bridge | `KoreBridge.Module` | |
| RTGSConnector.Module | rtgs | RTGS connector | `RTGSConnector.Module` | |
| MessagingRail.Adapters.Module | rails | 10 rail adapters | `MessagingRail.Adapters.Module` | |
| AzureEventGrid.Integration.Module | eventgrid | Event Grid ingress/egress | `AzureEventGrid.Integration.Module` | |
| SignalR.Integration.Module | realtime | Realtime push `/chatHub` | `KoreNet.API/Hubs/UnifiedChatHub.cs` | |

## MessagingRail adapters (10)
| Adapter | Rail | Gateway env var | Status |
|---|---|---|---|
| ACHAdapter | ACH Clearing | ACH_GATEWAY_URL | live-when-configured |
| RTGSAdapter | SARB RTGS | RTGS_GATEWAY_URL | live-when-configured |
| PASAAdapter | PASA | PASA_GATEWAY_URL | live-when-configured |
| FIXAdapter | FIX | (config) | live-when-configured |
| FpMLAdapter | FpML | (config) | live-when-configured |
| CardSettlementAdapter | Card settlement | (config) | live-when-configured |
| SEPAAdapter | SEPA CT | SEPA_GATEWAY_URL | live-when-configured (NEW) |
| FedwireAdapter | Fedwire | FEDWIRE_GATEWAY_URL | live-when-configured (NEW) |
| CHAPSAdapter | CHAPS | CHAPS_GATEWAY_URL | live-when-configured (NEW) |
| PayShapAdapter | PayShap | PAYSHAP_GATEWAY_URL | live-when-configured (NEW) |

> All adapters fail closed (report unhealthy / refuse ingest) when their gateway URL is unconfigured.
