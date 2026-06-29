# NETWORK ADAPTERS CATALOGUE

Runbook: RB-MASTER-SOVEREIGN-FULL-STACK-V1

Mode: SHADOW_ONLY

## Canonical Adapters

| Adapter | Role | Status |
|---|---|---|
| ApiKoreMesh.Module | Mesh API ingress/egress adapter | REGISTERED |
| SwiftGateway.Module | SWIFT bridge adapter | REGISTERED |
| KoreISO20022.Module | ISO20022 parsing/validation adapter | REGISTERED |
| KoreBridge.Module | Cross-domain bridge adapter | REGISTERED |
| RTGSConnector.Module | RTGS connector adapter | REGISTERED |
| MessagingRail.Adapters.Module | Multi-rail messaging adapter | REGISTERED |
| AzureEventGrid.Integration.Module | EventGrid integration adapter | REGISTERED |
| SignalR.Integration.Module | SignalR integration adapter | REGISTERED |

## Execution Constraints

- All adapter actions are shadow simulations only.
- No irreversible transport action generation.
- EventBus output with correlationId is mandatory.
