# KoreNet.API — Core Platform Gateway

**Module:** `KoreNet.API/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Framework:** ASP.NET Core on .NET 10
**Status:** Production

## 1. Abstract

KoreNet.API is the edge-facing control plane of the KoreNet sovereign-grade
financial orchestration platform. It is the only surface that external callers
— correspondent banks, internal portals, CLI operators, and bridge
counterparties — address directly. Everything else on the internal fabric
(Sentinel, LICK, KoreVault, KorePulse, KoreChain, and the rail connectors) is
reached through, and authorised by, this gateway.

The API is responsible for: authentication and authorisation (LICK-gated JWT
plus client-certificate mTLS), transfer orchestration (constructing the DAG
of evidence-producing steps required to move value), observation ingestion
(funnelling bank acknowledgements, SWIFT GPI events, and ISO 20022 messages
to Sentinel), and real-time notification (SignalR hubs for dashboards and
portals).

## 2. Scope & Positioning

KoreNet.API **is**:

- The sole external HTTP/HTTPS ingress to KoreNet.
- The transfer-orchestration front controller — requests arrive here, are
  validated, policy-gated, and dispatched to the downstream modules in the
  correct order.
- The ingestion point for external evidence (CAMT.053/054, MT103/MT910/MT950,
  PACS.008, provider webhooks) before it reaches Sentinel.
- The canonical source of operational REST contracts (OpenAPI / Swagger).

KoreNet.API **is not**:

- A settlement engine. It calls `KoreSettlement.Module` for that.
- A vault or ledger. It calls `KoreVault.Module` and `Fabric.Data`.
- A policy engine. It consults `Common.Fabric.Compliance` and `KoreGuard.Module`.
- A signer. It asks `LICK.Module` to sign and never holds LICK private keys.

## 3. Architecture

```
                  ┌────────────────────────────┐
   External       │        KoreNet.API         │
   (mTLS + JWT)──▶│                            │
                  │  Controllers                │
                  │  Handlers                   │
                  │  Hubs (SignalR)             │
                  └──────────┬─────────────────┘
                             │ gRPC on internal fabric
       ┌─────────────────────┼────────────────────────┐
       ▼                     ▼                        ▼
   Sentinel.Module      LICK.Module            KoreVault.Module
       │                     │                        │
       ▼                     ▼                        ▼
   Fabric.Data         KorePulse.Module      KoreChain (anchor)
```

The API is deployed as a stateless container (`deploy/korenet-api/Dockerfile`)
behind an AKS ingress. Vertical components:

- **Controllers** — REST surface under `/api/*`. Versioned; no business logic.
- **Handlers** — MediatR-style command/query handlers that implement the
  transfer DAG.
- **Hubs** — SignalR endpoints for the AdminPortal, InspectorGadget.Web and
  the CardManagementPortal BFF.
- **Interfaces** — typed clients for each downstream module. Each client is a
  thin gRPC wrapper generated from the module's `.proto` file.

## 4. Key Concepts

**UETR (Unique End-to-End Transaction Reference).** Every transfer that
enters KoreNet.API is assigned a UUIDv4 UETR (or adopts a caller-supplied
one) and is tracked end-to-end under that identifier — across modules,
across rails, and across the KoreChain anchor.

**Transfer DAG.** A transfer is modelled as a directed acyclic graph of
steps, each with an evidence requirement. KoreNet.API constructs the DAG
based on corridor, rail, and beneficiary mapping, then dispatches each step
in topological order.

**Beneficiary Mapping.** The static and dynamic beneficiary routing rules
documented in `KoreNet.API/BENEFICIARY-MAPPING-CONFIG.md`. The API resolves
beneficiary inputs (name, account, bank code) to a canonical beneficiary
record before dispatch.

**LICK Gate.** Every production endpoint requires a valid LICK-signed JWT
(HMAC-SHA256) plus a short-lived client certificate. A request that cannot
be LICK-validated is rejected with 401 before any handler is invoked.

## 5. Public Interfaces

### 5.1 REST (selected)

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/transfers` | Create and dispatch a transfer (returns UETR) |
| GET | `/api/transfers/{uetr}` | Read canonical state of a transfer |
| POST | `/api/transfers/{uetr}/observations` | Ingest external evidence |
| POST | `/api/transfers/{uetr}/cancel` | Attempt cancellation (evidence-gated) |
| GET | `/api/rails` | List active rails and per-corridor availability |
| GET | `/api/beneficiaries/{id}` | Read beneficiary canonical record |
| GET | `/healthz` and `/readyz` | Liveness and readiness for AKS |

### 5.2 SignalR Hubs

- `/hubs/transfers` — per-UETR state change notifications.
- `/hubs/ops` — operator-level event stream (consumed by InspectorGadget).

### 5.3 Webhooks & Inbound Adapters

Inbound messages from rails (FNB, ABSA, Capitec, Investec, HSBC-HK, Fedwire,
SWIFT) are normalised into Sentinel observations by the API's handlers. The
normalisers live in `Handlers/` and are selected by `content-type`,
`x-rail`, and certificate identity.

## 6. Security & Compliance

- **Transport.** TLS 1.3 everywhere. mTLS on every request — client
  certificates are issued by the Kore Collective internal CA and revoked via
  OCSP.
- **Authentication.** JWT bearer validated by `Common.Fabric.Auth` against
  `JwtValidationOptions`. Tokens must carry a LICK-derived `lick_sig` claim.
- **Authorisation.** Policy-based authorisation wires into
  `Common.Fabric.Compliance`. Sanctions, PEP, corridor, and entitlement
  checks all run before the handler executes.
- **Audit.** Every request is audited via `Common.Fabric.Audit`. Request and
  response payloads are SHA-256 hashed and appended to the per-UETR chain.
- **Secret handling.** Secrets are resolved through Azure Key Vault
  (`koreconfigsa`). The API never reads `.env` in production.

## 7. Data & Persistence

KoreNet.API itself is stateless. Persistence is delegated to `Fabric.Data`
(PostgreSQL, schema owned by `KoreNet.Persistence.Postgres`). The API caches
corridor, rail, and beneficiary catalogues in Redis with a 60-second TTL and
Service Bus–driven invalidation.

## 8. Operations

- **Deployment.** `Infrastructure/helm/korenet-umbrella/` installs the API
  alongside the module mesh. The per-API chart sets replica count, HPA
  targets, and Key Vault references.
- **Configuration.** `DEPLOYMENT.md` and `DEPLOYMENT-KV-SECRETS.md` enumerate
  the required environment variables and Key Vault entries.
- **Observability.** OpenTelemetry traces to the cluster collector; metrics
  scraped by Prometheus; request logs to Serilog → Log Analytics.
- **SLOs.** p99 latency < 250 ms for read endpoints, < 1 s for transfer
  creation, > 99.95% availability per month.

## 9. Integration Points

- **Upstream.** AdminPortal, CardManagementPortal BFF, InspectorGadget.Web,
  external correspondent bank systems, LICKCLI.
- **Downstream.** Sentinel.Module, LICK.Module, KoreVault.Module,
  KorePulse.Module, KoreOrchestrator.Module, KoreSettlement.Module,
  KoreBridge.Module, `korenet_infrastructure` rail connectors.

## 10. References

- `KoreNet.API/Controllers/`
- `KoreNet.API/Handlers/`
- `KoreNet.API/Hubs/`
- `KoreNet.API/Interfaces/`
- `KoreNet.API/DEPLOYMENT.md`
- `KoreNet.API/DEPLOYMENT-KV-SECRETS.md`
- `KoreNet.API/BENEFICIARY-MAPPING-CONFIG.md`
- `deploy/korenet-api/Dockerfile`
- `Infrastructure/helm/korenet-umbrella/`
