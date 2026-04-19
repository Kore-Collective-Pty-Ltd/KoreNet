# GBCC — Global Banking Correspondence and Clearing

**Modules:** `GBCC.Module/`, `GBCC.PerBankAutomation.Module/`, `GBCC.TransactionFlow/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

GBCC (Global Banking Correspondence and Clearing) is the module responsible
for how KoreNet talks to the correspondent banking world. It owns the
per-bank automation, the MT/ISO 20022 correspondence lifecycle (MT103,
MT910, MT950, PACS.008, CAMT.053/054), the ACK/NAK handling, and the
production of the "GBCC Ops Request" packs that correspondent banks use to
acknowledge KoreNet-originated operations. GBCC is the place where KoreNet
code meets the reality of bank operational SLAs.

## 2. Scope & Positioning

GBCC **is**:

- The per-bank automation library (one implementation per major
  correspondent).
- The assembler of outbound banking correspondence.
- The classifier of inbound banking correspondence.
- The source of RM-facing operational packs.

GBCC **is not**:

- The rail connector. Rail connectors (FNB, ABSA, Capitec, Investec,
  Fedwire, SARB, HSBC-HK, Citibank, etc.) live in
  `korenet_infrastructure` and `CoreBanking.Connectors.Module`.
- The settlement engine. Settlement lives in `KoreSettlement.Module`.
- The evidence store. Evidence lives in `Sentinel.Module`.

## 3. Architecture

```
  KoreSettlement ─▶ ┌─────────────────────────────┐
                    │           GBCC.Module       │
  PayLockX ──────▶ │                              │
                    │  PerBankAutomation          │
                    │  TransactionFlow            │
                    │  Correspondence Assembler    │
                    │  ACK/NAK Classifier          │
                    └──────────┬──────────────────┘
                               │
                               ▼
                   rail connectors + SwiftGateway
```

`GBCC.PerBankAutomation.Module` contains per-bank flow implementations
(templates, document packs, SLA thresholds). `GBCC.TransactionFlow`
models the state-driven outbound + inbound lifecycle.

## 4. Key Concepts

**GBCC Ops Request.** A structured correspondence pack sent to an
originating bank to request authorisation or acknowledgement of a
KoreNet-originated operation (see repository artefacts such as
`GBCC_Ops_Request_FNB_ACK_*`).

**MT Message Family.** MT103 (single customer credit transfer), MT910
(confirmation of credit), MT950 (statement message), MT103 REMIT variants.
GBCC assembles and parses all of these via the shared helpers in
`KoreISO20022.Module/`.

**Per-Bank Automation.** Each correspondent has its own quirks — FNB
Dynamics, Investec Electronic Account, ABSA Treasury, HSBC-HK redirect,
Capitec recall. Each is a first-class automation under
`GBCC.PerBankAutomation`.

**MT910 Credit Confirmation.** The primary evidence type that moves a
transfer from `IN_CLEARING` to `CREDITED` in Sentinel.

**CAMT.053/054.** ISO 20022 bank statement (053) and credit notification
(054); GBCC parses these on inbound.

## 5. Public Interfaces

### 5.1 REST

- `POST /api/gbcc/correspondence` — request outbound correspondence.
- `POST /api/gbcc/correspondence/{id}/ack` — record ACK receipt.
- `POST /api/gbcc/ops-request` — generate an ops-request pack.
- `GET /api/gbcc/flows/{uetr}` — read current correspondence flow state.

### 5.2 gRPC

- `AssembleCorrespondence`, `ClassifyInbound`, `GetFlowState`.

## 6. Security & Compliance

- Every assembled pack is LICK-signed before export.
- Inbound correspondence is SHA-256 hashed and dedup-checked before being
  relayed to Sentinel.
- PDF packs follow the Kore Collective template (A4, word-wrapped tables,
  header/footer reservation, no page-break splitting mid-section).

## 7. Data & Persistence

PostgreSQL via `Fabric.Data`, tables under the GBCC schema. PDFs and raw
MT/CAMT payloads stored under Azure Blob (`koreconfigsa`) and referenced
by hash from the database.

## 8. Operations

- **Deployment.** AKS workload; per-bank automations are feature-flagged.
- **Observability.** Per-bank ACK latency, NAK rate, MT910-to-credit
  latency, ops-request completion rate.

## 9. Integration Points

- **Upstream.** KoreSettlement.Module, PayLockX, KoreNet.API.
- **Downstream.** rail connectors, SwiftGateway.Module, Sentinel.Module,
  KoreChain.

## 10. References

- `GBCC.Module/`
- `GBCC.PerBankAutomation.Module/`
- `GBCC.TransactionFlow/`
- `KoreISO20022.Module/`
- `SwiftGateway.Module/`
- `CoreBanking.Connectors.Module/`
