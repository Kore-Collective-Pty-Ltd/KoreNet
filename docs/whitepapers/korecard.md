# KoreCard — Card Issuance and Processing

**Modules:** `KoreCard.Module/` with `KoreCardGateway.Module/`, `KoreCardOrchestrator.Module/`, `KoreVirtualCardManager.Module/`, `CardProcessor.Module/`, `CardTokenVault.Module/`, `CardCorrespondence.Module/`, `CardManagementPortal.Module/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production (PCI-DSS Level 1 target)

## 1. Abstract

KoreCard is the complete card issuance and processing platform of
KoreNet. It covers the full lifecycle of a KoreNet-issued card — physical
or virtual, prepaid or credit, consumer or corporate — from issuance
through tokenisation, authorisation, clearing, settlement, correspondence,
and reconciliation. KoreCard is designed to PCI-DSS Level 1 requirements
and to interoperate with the wider KoreNet rails via the
KoreCardGateway.

## 2. Scope & Positioning

KoreCard **is**:

- Card issuance (physical, virtual).
- Authorisation, clearing, and settlement handling.
- Card tokenisation (secure token vault).
- Card-related correspondence (charge-backs, disputes, statements).
- Card portal BFFs and operator dashboards.

KoreCard **is not**:

- A card scheme. Scheme connectivity is a separate concern wired into
  `CardProcessor.Module`.
- A consumer-facing mobile app. That lives in `KoreNetMobileApp/`.

## 3. Architecture

```
  KoreNet.API ─▶ ┌─────────────────────────────────────┐
                 │             KoreCard suite          │
  MobileApp ──▶ │                                      │
                 │  KoreCard.Module (issuance)          │
                 │  KoreCardGateway.Module (auth/clear) │
                 │  KoreCardOrchestrator.Module         │
                 │  KoreVirtualCardManager.Module       │
                 │  CardProcessor.Module                │
                 │  CardTokenVault.Module               │
                 │  CardCorrespondence.Module           │
                 │  CardManagementPortal.Module (BFF)   │
                 └──────────┬──────────────────────────┘
                            │
            ┌───────────────┼───────────────┐
            ▼               ▼               ▼
        KoreVault        LICK          KoreChain
```

Swagger is exposed with title "KoreCard API" (see `Program.cs`).
Serilog is configured to emit to stdout and rolling files under
`logs/korecard-*.log`.

## 4. Key Concepts

**PAN / Token.** PANs are never stored outside `CardTokenVault.Module`.
All downstream services operate on opaque tokens.

**Virtual Card.** A dynamically-issued card instance, short-lived or
scoped to a specific merchant or transaction, managed by
`KoreVirtualCardManager.Module`.

**Authorisation Flow.** Real-time approval path; authorisations are
Sentinel-observed and LICK-signed.

**Settlement Flow.** Scheduled settlement to the card scheme; runs
through `KoreSettlement.Module` but uses `CardProcessor.Module` specific
message formats.

**Correspondence.** Charge-back and dispute documents assembled by
`CardCorrespondence.Module` following the Kore Collective template.

## 5. Public Interfaces

### 5.1 REST (selected)

- `POST /api/korecard/issue` — issue a card.
- `POST /api/korecard/authorise` — authorisation request.
- `POST /api/korecard/clear` — clear an authorised transaction.
- `POST /api/korecard/settle` — end-of-day settlement trigger.
- `POST /api/korecard/disputes` — raise a dispute.
- `GET /api/korecard/cards/{id}` — read card (tokenised view).

### 5.2 Webhooks

Inbound webhooks from card schemes and processors land at
`KoreCard.Module/Webhooks/` and are normalised onto the KorePulse stream
before they reach Sentinel.

## 6. Security & Compliance

- **PCI-DSS Level 1.** CardTokenVault isolates PAN storage. Only
  PCI-scoped workloads may dereference tokens. TLS 1.3 and mTLS
  everywhere.
- **KoreGuard.** `KoreGuard.Module.Services` is wired into the issuance
  and authorisation paths for fraud and velocity checks.
- **LICK-signing.** Every card lifecycle event is LICK-signed.
- **Audit.** Events anchored to KoreChain with the same cadence as the
  rest of KoreNet.

## 7. Data & Persistence

- PCI-scoped PAN storage in `CardTokenVault.Module`, using Azure Key
  Vault-wrapped DEKs.
- Non-PCI card metadata in the shared PostgreSQL cluster via
  `Fabric.Data.Data`.

## 8. Operations

- **Deployment.** PCI-scoped namespace on AKS; strict egress to scheme
  endpoints.
- **Observability.** Authorisation rate, decline rate, settlement lag,
  dispute aging.
- **Change control.** Deployment follows PCI change-management; each
  release requires a LICK-signed deployment manifest.

## 9. Integration Points

- **Upstream.** CardManagementPortal, KoreNetMobileApp, KoreNet.API.
- **Downstream.** Card schemes, KoreSettlement.Module, KoreVault.Module,
  KoreChain, KoreGuard.Module.

## 10. References

- `KoreCard.Module/`
- `KoreCardGateway.Module/`
- `KoreCardOrchestrator.Module/`
- `KoreVirtualCardManager.Module/`
- `CardProcessor.Module/`
- `CardTokenVault.Module/`
- `CardCorrespondence.Module/`
- `CardManagementPortal.Module/`
- `CardManagementPortal/` (BFF + portal)
