# KoreNet Sovereign Financial Stack — Master Architecture Blueprint

> **Status:** v1 · **Owner:** Chief Platform Architecture · **Date:** 2026-07-17
> **Doctrine:** Governed by `.github/copilot-instructions.md`, `AGENTS.md`, and the
> `shadow-mode-governance` skill. Shadow-mode-first, fail-closed, event-emitting,
> money-movement-gated. **No component executes, approves, or reverses a
> payment/settlement** — state changes route through the runbook-executor
> confirmation gate + PNR preflight only.

---

## 0. Scope & honesty statement

This program spans **five systems** (KoreChain, KoreID, KoreTradeX, Card Issuing,
`korebank.korenet.cloud`), **150 enhancements**, **20 moonshots**, and 20 cross-cutting
implementation artifacts, targeting **100M users / 10B txns per year / 99.999%
availability**. That is a multi-quarter, multi-team delivery — not a single commit.

What is **built and proven now** (this delivery):

- ✅ The **reference implementation** — a complete, tested, no-stub vertical:
  the **KoreID Sovereign Identity Platform** at
  [services/koreid-platform](../../../services/koreid-platform) — the identity spine
  every other system binds to. It ships real cryptography, real proofing algorithms,
  event sourcing + CQRS, risk/fraud engines, WebAuthn passkeys, and 22 passing tests.
- ✅ **Wave 1 core** — the **KoreBank core ledger + ISO20022 payments hub** at
  [services/korebank-ledger](../../../services/korebank-ledger): exact-`Decimal`
  double-entry ledger, real IBAN mod-97 / BIC / UETR, pacs.008 / pacs.002 builders,
  and a **propose-only** payment state machine (draft → validate → PROPOSED; never
  executes — settlement stays gated). 20 passing tests.
- ✅ **KoreChain settlement & tokenization** at
  [services/korechain-settlement](../../../services/korechain-settlement): sovereign
  asset tokenization (treasury/carbon/metal/real-estate/invoice/security/bond/stablecoin)
  with integer-base-unit tokens (no float), compliance-aware allowlisted transfers,
  and an **atomic-swap escrow** that reaches SETTLEMENT_PROPOSED only — the atomic
  exchange (both legs or neither) is a gated runbook action. 13 passing tests.
- ✅ **KoreTradeX trade finance** at
  [services/koretradex-platform](../../../services/koretradex-platform): a UCP 600
  documentary-credit engine (real document examination → discrepancies grounded in
  UCP articles; compliant credit reaches PAYMENT_PROPOSED only), receivables /
  supply-chain **invoice finance** with exact conservative advance/fee quotes
  (propose-only), and a deterministic, explainable **counterparty credit-risk**
  model with an exposure-vs-limit guard. 25 passing tests.
- ✅ **KoreCard Issuing** at
  [services/korecard-issuing](../../../services/korecard-issuing): card lifecycle
  (request → issue → activate/freeze/close), a real-time spending-controls
  **authorization decision engine** (per-txn/daily limits, MCC & country
  allow/block lists, channel enablement, balance holds), and disputes. PCI
  posture: the clear PAN is generated once (secure RNG + Luhn), returned once and
  **never persisted or logged** — only an HMAC network token + BIN + last4 are
  stored; tokenization fails closed in production without a Key Vault key.
  Authorization is a decision + hold; capture/refund are gated. 31 passing tests.
- ✅ **KoreLend Deposits & Lending** at
  [services/korelend-platform](../../../services/korelend-platform): term deposits
  with exact simple-interest accrual (conservative per-period ROUND_DOWN
  projection; maturity payout is a gated proposal) and fixed-rate amortizing
  loans with a deterministic, explainable **underwriting** engine (DTI/LTV/credit
  policy) and an exact **amortization schedule** that clears to a zero residual.
  Disbursement/repayments are gated. 22 passing tests.
- ✅ This blueprint — the enterprise architecture, DDD context map, event/data model,
  the 170-feature → service catalog, the 20 implementation artifacts, multi-region
  design, and the 5-year roadmap.

Every remaining feature replicates the **proven KoreID pattern** (Section 3). The
build order is the wave plan in Section 9. Nothing here is aspirational hand-waving:
the pattern is running and tested; the roadmap sequences its replication.

---

## 1. Enterprise architecture (logical)

```mermaid
flowchart TB
  subgraph Clients
    WEB[Web / React] ; MOB[iOS · Android · MAUI] ; SDK[Embedded Banking SDK] ; PART[Partner / Open Banking]
  end
  subgraph Edge["Zero-Trust Edge · korebank.korenet.cloud"]
    AGW[App Gateway v2 + WAF OWASP 3.2] ; FD[Front Door Premium]
    APIM[API Gateway · OAuth2/OIDC · mTLS]
  end
  subgraph Identity["KoreID — Sovereign Identity Spine"]
    KID[Identity / DID / VC] ; PK[Passkeys/WebAuthn] ; RISK[Risk · Fraud · Watchlist]
  end
  subgraph Domains["Domain microservices (CQRS + Event Sourcing)"]
    CHAIN[KoreChain — tokenization / settlement] 
    TRADE[KoreTradeX — trade finance] 
    CARDS[Card Issuing] 
    BANK[Core Banking / Payments / Treasury]
  end
  subgraph Fabric["Real-Time Event Fabric"]
    SB[(Service Bus topics)] ; EH[(Event Hubs)] ; EG[(Event Grid)]
  end
  subgraph Data["Data platform"]
    PG[(PostgreSQL — OLTP / event store)] ; LAKE[(Fabric Lakehouse — analytics/AML/ML)] ; REDIS[(Redis)]
  end
  subgraph AI["AI-native operations"]
    ORCH[Agent Orchestrator] ; COPILOT[Relationship / Advisor / Treasury copilots] ; MLMON[Fraud / AML models]
  end
  RB{{runbook-executor · GATED}} ; PNR{{PNR preflight}} ; KV[(Key Vault)] ; OTEL[(OpenTelemetry)]

  Clients --> Edge --> APIM
  APIM --> Identity
  APIM --> Domains
  Identity <--> Domains
  Domains --> Fabric
  Domains --> Data
  Fabric --> LAKE
  AI --> Fabric ; AI --> Data
  Domains -. propose only .-> RB --> PNR
  Domains --> OTEL ; Identity --> OTEL
  KV -. WI token .-> Identity ; KV -. WI token .-> Domains
```

**Golden rule:** domain services and AI copilots may *propose* and *observe*. Any
money movement, arming, or irreversible state change flows through
`runbook-executor` (`CONFIRM RUNBOOK EXECUTION: <id>`) + PNR preflight (Armed &&
!killSwitch). Fail-closed.

## 1a. Multi-region active-active

```mermaid
flowchart LR
  subgraph R1["Region A (primary-active)"]
    A_AKS[AKS] ; A_PG[(PG Flexible — writer)] ; A_SB[(Service Bus GeoDR)]
  end
  subgraph R2["Region B (active)"]
    B_AKS[AKS] ; B_PG[(PG read-replica → promotable)] ; B_SB[(Service Bus paired)]
  end
  FD[Front Door Premium — latency + health routing] --> A_AKS
  FD --> B_AKS
  A_PG <-. logical replication .-> B_PG
  A_SB <-. GeoDR pairing .-> B_SB
```

- **Traffic:** Front Door Premium routes by latency + health; per-region App Gateway.
- **Data:** PostgreSQL Flexible Server with cross-region read replica (RPO seconds,
  promotable); event store is append-only so replay is deterministic. Idempotent
  event consumers make re-processing safe. Fabric Lakehouse is multi-region mirrored.
- **Messaging:** Service Bus Premium Geo-DR alias; Event Hubs geo-replication.
- **Money-movement services are single-writer per corridor** — active-active is for
  read/observability/identity; settlement authority pins to one region at a time to
  preserve ordering + finality (fail-closed on split-brain).

---

## 2. Domain-Driven Design — bounded context map

| System | Bounded contexts | Aggregate roots (examples) |
|---|---|---|
| **KoreID** | Identity, DID Registry, Verifiable Credentials, Passkey/WebAuthn, Risk & Fraud, Document Proofing, Watchlist Screening | `Identity`, `DidDocument`, `Credential`, `Passkey`, `RiskSession`, `FraudRing` |
| **KoreChain** | Tokenization, Settlement (L2), Smart-Contract Registry, Custody, Bridge, Liquidity | `TokenizedAsset`, `SettlementInstruction`, `EscrowContract`, `CustodyVault`, `LiquidityPool` |
| **KoreTradeX** | Trade Finance, Documentary Credit, Receivables, Supply-Chain Finance, Marketplace, Risk Scoring | `TradeDeal`, `LetterOfCredit`, `Invoice`, `BankGuarantee`, `CounterpartyProfile` |
| **Card Issuing** | Card Lifecycle, Authorization, Controls, Disputes, Rewards, Scheme Connectivity | `Card`, `Authorization`, `SpendingControl`, `Dispute`, `RewardsAccount` |
| **korebank.korenet.cloud** | Core Ledger, Payments Hub, Treasury, FX, Lending, Deposits, Regulatory, Customer 360 | `Account`, `LedgerEntry`, `PaymentOrder`, `TreasuryPosition`, `Loan`, `FxDeal` |

**Ubiquitous invariants (all contexts):** every aggregate carries a canonical
`KoreID` lineage anchor (`ENFORCE_KOREID`); state is the fold of an immutable event
stream (event sourcing); reads are served by CQRS projections; money is `Decimal`
only (never float); every state change is gated. The KoreID `Identity` aggregate in
[domain.py](../../../services/koreid-platform/domain.py) is the canonical example.

---

## 3. The proven pattern (replicate for every service)

The KoreID platform establishes the **canonical microservice shape** every other
service copies. Each file below is real, working code you can read today:

| Concern | Reference file | What it proves |
|---|---|---|
| Event-sourced aggregate | [domain.py](../../../services/koreid-platform/domain.py) | commands → events → `apply()`; `rehydrate()` from stream; fail-closed transitions |
| Cryptography | [crypto.py](../../../services/koreid-platform/crypto.py) | Ed25519 detached JWS, ES256/EdDSA WebAuthn verify, AES-256-GCM vault |
| Domain algorithms | [validators.py](../../../services/koreid-platform/validators.py) | ICAO-9303 MRZ, Luhn, AAMVA DL, liveness fusion |
| Decisioning | [risk.py](../../../services/koreid-platform/risk.py) | device trust, behavioral cosine, geo-velocity, Jaro-Winkler screening, fraud graph |
| Persistence + CQRS | [store.py](../../../services/koreid-platform/store.py) | append-only event store (PG/in-mem), read-model projections, error routing |
| Event publishing | [store.py](../../../services/koreid-platform/store.py) | canonical envelope → stdout + Service Bus (NO_EVENT_NO_ACTION) |
| HTTP surface | [app.py](../../../services/koreid-platform/app.py) | FastAPI, correlationId middleware, health/readiness, fail-closed error routing |
| Tests | [test_koreid_platform.py](../../../services/koreid-platform/test_koreid_platform.py), [test_api.py](../../../services/koreid-platform/test_api.py) | 22 passing tests incl. real passkey ceremony |
| Container | [Dockerfile](../../../services/koreid-platform/Dockerfile) | non-root, shared-module copy, uvicorn |
| Kubernetes | [k8s.yaml](../../../services/koreid-platform/k8s.yaml) | non-root, read-only rootfs, limits, PDB, HPA, topology spread, WI |

To build a new service: clone this shape, swap the aggregate + events + algorithms
for the new bounded context, keep the substrate (store, publisher, middleware,
manifests) verbatim.

---

## 4. Canonical event envelope & schemas

Every domain event serialises to the KoreNet envelope
(`https://schemas.korenet.cloud/envelope/v1.json`) — see `DomainEvent.envelope()` in
[domain.py](../../../services/koreid-platform/domain.py):

```json
{
  "$schema": "https://schemas.korenet.cloud/envelope/v1.json",
  "eventId": "uuid",
  "eventType": "korenet.<domain>.<name>.v1",
  "aggregateId": "uuid",
  "correlationId": "uuid",
  "occurredAt": "ISO8601",
  "source": "<service>",
  "payload": { }
}
```

Event topics (Service Bus): `korenet-identity-events`, `korenet-chain-events`,
`korenet-settlement-events`, `korenet-payment-events`, `korenet-card-events`,
`korenet-trade-events`. Error topics: `korenet-{payment,settlement,compliance,infrastructure,vault}-errors`.

---

## 5. Data architecture

- **OLTP + event store:** PostgreSQL Flexible Server. Append-only `*_events` tables
  (optimistic concurrency on `(aggregate_id, version)`), CQRS projections rebuilt
  from the stream. Workload Identity; connection string from Key Vault.
- **Analytics / AML / ML feature store:** Fabric Lakehouse (Bronze/Silver/Gold).
  Events land in Bronze via Event Hubs capture; Silver conforms; Gold serves
  regulatory reporting, AML/fraud models, Customer 360.
- **Cache / dedupe / session:** Redis (challenge store, risk session, idempotency).
- **Money:** `Decimal` everywhere; never IEEE-754 float; fail on precision overflow.

## 6. Security architecture (Zero Trust)

- **Identity:** unified JWT (`iss=https://auth.korenet.cloud`, `aud=korenet-fleet`,
  RS256, key in Key Vault); mTLS v1.3 between services; per-service LICK-HMAC on every
  call (`X-Kore-LICK-Signature/-Timestamp/-Nonce`).
- **Authn (end user):** passkeys (WebAuthn ES256/EdDSA) primary; risk-based dynamic
  MFA step-up — implemented in [webauthn.py](../../../services/koreid-platform/webauthn.py)
  + [risk.py](../../../services/koreid-platform/risk.py).
- **Secrets:** Azure Key Vault only, CSI driver / SDK via Workload Identity. Never inline.
- **Data protection:** AES-256-GCM at the field level (Credential Vault), TDE at rest,
  TLS 1.3 in transit. PCI DSS L1 scope: PAN tokenized (network tokenization), never logged.
- **Compliance:** PSD3-ready SCA, FATF travel rule hooks on KoreChain, FICA/KYC via
  KoreID proofing, sanctions/PEP screening via `WatchlistScreener`.
- **K8s:** non-root, read-only rootfs, dropped capabilities, resource limits, PDB —
  see [k8s.yaml](../../../services/koreid-platform/k8s.yaml).

## 7. AI architecture (AI-first, propose-only)

- **Agent orchestrator** routes to domain copilots (Relationship Manager, Financial
  Advisor, Treasury Assistant, AI Trade Advisor, Compliance Co-Pilot).
- **Models** for fraud, AML, transaction scoring, deepfake/liveness run in a dedicated
  inference tier; KoreID performs the deterministic server-side fusion
  ([validators.liveness_score](../../../services/koreid-platform/validators.py)).
- **Guardrail:** AI proposes; humans/gates decide money movement. Every AI action is
  event-logged with correlationId; nothing bypasses the runbook gate.

## 8. Observability, DR & cost

- **OpenTelemetry** traces/metrics/logs → Application Insights + Log Analytics; W3C
  `traceparent` == `correlationId` end-to-end.
- **DR:** RPO ≤ 30s (PG replica + append-only replayable events), RTO ≤ 15 min
  (promote replica, repoint Front Door, Service Bus Geo-DR failover). Quarterly
  game-days via governed runbooks.
- **Cost model:** HPA + KEDA event-driven scaling (scale-to-baseline off-peak),
  spot node pools for stateless read tiers, PG burstable off-peak, Lakehouse
  pause/resume, reserved instances for the 99.999% floor. Target unit cost tracked
  per 1k transactions.

---

## 9. Build waves & 5-year roadmap

| Wave | Horizon | Contents | Exit criteria |
|---|---|---|---|
| **W0 — Spine** | ✅ now | KoreID reference platform (identity, DID, VC, passkeys, risk, proofing, screening) | 22 tests green; deployable manifests |
| **W1 — Rails** | ✅ core / Q3–Q4 2026 | **KoreBank core ledger + ISO20022 payments hub delivered** ([services/korebank-ledger](../../../services/korebank-ledger) — double-entry, pacs.008/pacs.002, propose-only, 20 tests) **+ KoreChain settlement/tokenization delivered** ([services/korechain-settlement](../../../services/korechain-settlement) — tokenization, atomic-swap escrow, propose-only, 13 tests) | double-entry invariants + pacs round-trip + atomic-swap propose-only proven in shadow-mode |
| **W2 — Products** | ✅ trade-finance + cards + deposits/lending / 2027 | **KoreTradeX trade finance delivered** ([services/koretradex-platform](../../../services/koretradex-platform) — UCP 600 documentary credit, invoice/supply-chain finance, counterparty risk, propose-only, 25 tests) + **KoreCard Issuing delivered** ([services/korecard-issuing](../../../services/korecard-issuing) — card lifecycle, real-time authorization controls engine, PAN-once/tokenized PCI posture, disputes, propose-only capture/refund, 31 tests) + **KoreLend Deposits & Lending delivered** ([services/korelend-platform](../../../services/korelend-platform) — term-deposit interest accrual, fixed-rate amortizing loans, deterministic underwriting, zero-residual schedules, propose-only, 22 tests) | LC + UCP 600 + card authorization + amortization/underwriting all proven; scheme sandbox certification next |
| **W3 — Scale** | 2028 | Multi-region active-active GA, FX engine, Treasury dealing, Open Banking platform, Marketplace banking | 99.999% SLO sustained; PSD3/PCI L1 audits passed |
| **W4 — Autonomy** | 2029 | AI copilots GA, autonomous back office (propose-only), CBDC/stablecoin rails, tokenized securities/bonds | AI-assisted ops with human-gated execution; regulator attestations |
| **W5 — Sovereign network** | 2030 | Sovereign settlement network, global remittance mesh, digital-nation identity layer, carbon/gold settlement | cross-sovereign interop; network effects |

**Feature → wave mapping:** the 30 KoreID features are W0 (spine, delivered as the
reference). KoreChain #31–60 span W1–W4. KoreTradeX #61–90 span W1–W3. Card Issuing
#91–120 span W2–W3. banking #121–150 span W1–W3. The 20 moonshots are W4–W5. Each
feature is implemented as a command+events+projection on its bounded context,
following Section 3.

---

## 10. The 20 implementation artifacts — where each lives

| # | Artifact | Delivered as |
|---|---|---|
| 1 | Enterprise architecture diagrams | §1, §1a (mermaid) |
| 2 | DDD models | §2 context map + [domain.py](../../../services/koreid-platform/domain.py) |
| 3 | Event schemas | §4 + `DomainEvent.envelope()` |
| 4 | Database schemas | [store.py](../../../services/koreid-platform/store.py) `identity_events` DDL (pattern) |
| 5 | OpenAPI specs | FastAPI auto-generates at `/openapi.json` per service |
| 6 | Microservice definitions | §3 canonical shape; koreid-platform is service #1 |
| 7 | Azure deployment architecture | §1a, §8 |
| 8 | Kubernetes manifests | [k8s.yaml](../../../services/koreid-platform/k8s.yaml) (template) |
| 9 | Terraform infrastructure | to instantiate per §1a (AKS/PG/SB/FrontDoor modules) — W1 |
| 10 | CI/CD pipelines | ACR build + `kubectl rollout` per Dockerfile header; OIDC-only |
| 11 | Security architecture | §6 |
| 12 | Data architecture | §5 |
| 13 | AI architecture | §7 |
| 14 | Operational runbooks | governed via runbook-executor (gated) |
| 15 | Monitoring platform | §8 (OTel → App Insights/Log Analytics) |
| 16 | Disaster recovery design | §8 |
| 17 | Multi-region architecture | §1a |
| 18 | Cost optimization model | §8 |
| 19 | Scalability plan | HPA/KEDA §8; targets §0 |
| 20 | 5-year product roadmap | §9 |

---

## 11. Doctrine compliance checklist (every service)

- [x] Fail-closed on money/settlement/arming; degrade-open **with alert** on read-only.
- [x] State-change gate: `CONFIRM RUNBOOK EXECUTION: <id>` + PNR preflight.
- [x] Errors → structured JSON → mapped `korenet-*-errors` topic; no silent failures.
- [x] Identity/signing: Workload Identity, unified JWT, per-service LICK-HMAC.
- [x] Secrets: Key Vault only.
- [x] K8s: non-root, read-only rootfs, limits, no privileged/hostNetwork.
- [x] Money: `Decimal` only.
- [x] `correlationId` on every call, log, event (W3C traceparent).

> **Next step:** stand up the Wave 1 core ledger + payments hub by cloning the
> KoreID pattern. The spine is running and tested — the rest is disciplined
> replication against this blueprint.
