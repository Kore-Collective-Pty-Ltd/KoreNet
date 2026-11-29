# Onboarding Pack — Sylvester (Fintech Tenant)

**Prepared for:** Sylvester ("the Tenant")
**Counterparty:** Kore Collective Pty Ltd / KoreNet ("KoreNet")
**Tenant ID:** `TENANT-SYLVESTER` (applicationId), slug `sylvester`
**Status:** DECLARED — provisioning gated on runbook `RB-SYLVESTER-TENANT-ONBOARD-001`
**Honesty rule:** this pack describes declared and intended topology. Nothing in it
is a payment instruction, a bank-confirmed fact, proof of funds, or an assertion of
live settlement. No password, secret, private key, token or complete certificate
appears in this document.

---

## Part 1 — Welcome Letter

Dear Sylvester team,

Welcome to KoreNet.

This pack formalises the reciprocal arrangement between our organisations:

- **You bring the rails.** Sylvester's payment channels — the book-transfer,
  EFT, RTC and PayShap channels you confirm in the onboarding wizard — become
  reachable to KoreNet as enrolled tenant rails, through the secure pipeline
  described in this pack.
- **We bring universal settlement.** KoreNet grants Sylvester access to our
  universal settlement capability — a facility your platform does not hold
  today — exercised through your tenant gateway under the settlement authority
  controls described in Part 7.

Your tenant pipeline is a dedicated mTLS gateway at
`https://sylvester.korenet.cloud`, fronting seven rails modules: banking,
messaging, settlement, vector-zulu compatibility, PayShap payments, tenant
platform and settlement control. All traffic is authenticated end to end — mutual TLS 1.3,
RS256 JSON Web Tokens and per-tenant LICK request signing — and every request
carries a correlation ID for joint traceability.

Your pack also declares a KoreNet-internal **intra account**,
`SYLVESTER-INTRA-ZAR-001` — a book account on the KoreNet ledger for
intra-ledger transfers between your tenant accounts over the
`INTRA_BANK_BOOK_TRANSFER` rail. It is declared unopened, holds no asserted
balance, and is created only at provisioning.

Onboarding is deliberately sequenced: the wizard first, identity and
certificates second, provisioning third, live rails last. No step may be
skipped, and nothing moves money until both sides have completed the gated
activation ceremony described in Part 5.

We look forward to building with you.

**KoreNet Onboarding**
onboarding@korenet.cloud

---

## Part 2 — Instructions

Complete these steps in order. Do not mark a step done until its evidence exists.

| # | Step | Owner | Output |
|---|---|---|---|
| 1 | Complete the Bank Onboarding wizard (link below) | Sylvester | `KN-BANK-xxxxxxxx` reference |
| 2 | Nominate one technical operator and their email (`operatorEmail`) | Sylvester | Registered operator contact |
| 3 | Enrol your rails modules and named users in the wizard | Sylvester | Rails + user manifest |
| 4 | Exchange mTLS material over the nominated secure channel | Both | Client cert/key/CA issued |
| 5 | KoreNet provisions the tenant (runbook, Part 5) | KoreNet | Tenant + gateway live |
| 6 | Verify first authenticated call (Part 4) | Both | 200 on `/api/tenant/` |
| 7 | Gated activation ceremony for live rails | Both | Rails enabled |

**Your onboarding wizard:** `https://banks.korenet.cloud/`

- The form captures institution name, licence number, country, contacts and
  required payment rails — select **INTRA_BANK_BOOK_TRANSFER, EFT, REAL_TIME
  (RTC) and PayShap**, and name the sponsor bank behind each external rail.
- Submission returns a reference in the form `KN-BANK-XXXXXXXX`. Quote it in
  all onboarding correspondence.
- Status endpoint: `https://bank-onboarding.korenet.cloud/status`
- Document upload endpoint: `https://bank-onboarding.korenet.cloud/upload`
- Programme API: `https://bank-onboarding.korenet.cloud/api/onboard`

**What the wizard sets up for you:** your rails module entitlements, your
initial named users and operator contact, your intra account request
(`SYLVESTER-INTRA-ZAR-001`), and — for KoreNet — access across your enrolled
rail set.

---

## Part 3 — Setup Guide

### 3.1 What Sylvester provides

| Item | Form | Notes |
|---|---|---|
| Legal entity + licence details | Wizard fields | As per your regulator registration |
| Operator email | Wizard / secure channel | Becomes the tenant's operator of record |
| Named users | Wizard | Individual identities per person — no shared accounts |
| Public endpoint metadata | Secure channel | Confirmed base URLs only; never guessed |
| Test plan sign-off | Secure channel | Required before activation ceremony |

### 3.2 What KoreNet provides

| Item | Form | Notes |
|---|---|---|
| Tenant gateway | `https://sylvester.korenet.cloud` | mTLS + JWT enforced at ingress |
| Admin domain | `https://sylvester-admin.korenet.cloud` | Declared; enabled at provisioning |
| Intra account | `SYLVESTER-INTRA-ZAR-001` (ZAR) | Declared unopened; created at provisioning |
| mTLS client certificate | Secure exchange only | Issued from `koreconfigsa` objects `sylvester-mtls-client-*` |
| Tenant JWT contract | Part 7 | Issuer `https://auth.korenet.cloud`, audience `korenet-fleet`, RS256 |
| LICK signing key | Secure exchange only | Per-tenant HMAC-SHA256; headers in Part 7 |

### 3.3 Security prerequisites (non-negotiable)

- TLS 1.3 minimum on every hop; client certificate required at ingress.
- No credential of any kind travels by ordinary email or chat. Certificate and
  key material moves only over the mutually authenticated channel nominated
  during wizard enrolment.
- Secrets live in Azure Key Vault (`koreconfigsa`) or your equivalent vault —
  never in config files, code, or tickets.
- Egress: allowlist `sylvester.korenet.cloud` (443) from your integration hosts.

---

## Part 4 — Getting Started

**Hour 0–4.** Complete the wizard; record your `KN-BANK-` reference; nominate
your technical operator.

**Hour 4–24.** KoreNet reviews the application, provisions your workload
identity and issues mTLS material; the tenant runbook (Part 5) executes under
its gate. You receive your certificate bundle over the secure channel.

**First verified call.** Once provisioning confirms, from an allowlisted host:

1. Present the client certificate and call `GET https://sylvester.korenet.cloud/health`
   — expect `{"status":"healthy","tenant":"sylvester","movesMoney":false}`.
2. Acquire a tenant JWT and call `GET /api/tenant/` — expect an authenticated
   200 with your tenant context.
3. Call `GET /api/rails/` — your enrolled rails modules are listed in
   `DECLARED` state.

**Posture until activation.** Everything reads, nothing transmits. Rails are
visible but disabled; the intra account is observable but unopened; universal
settlement is observe-only; no call may assert settlement, credit or finality
until the activation ceremony.

---

## Part 5 — Tenant Runbook

**`RB-SYLVESTER-TENANT-ONBOARD-001`** — the single governed path that provisions
this tenant. It is executed by KoreNet operations only; tenants never run it.

| Contract term | Value |
|---|---|
| Risk | HIGH |
| movesMoney | false |
| setsCustomerVisible | true |
| dryRunByDefault | true |
| failClosed / autoRollback | true / true |
| Gates | PNR preflight + RS256 approval envelope + exact confirmation phrase |

**Inputs** (all required): `applicationId=TENANT-SYLVESTER`,
`institutionName=Sylvester`, `bankSlug=sylvester`, `operatorEmail`,
`workloadIdentityClientId`, `manifestSha256`, `executionIntentObject`.
Optional: `apiBaseUrl`, `execute`.

**What it does:** posts the tenant to the KoreNet tenant API, verifies the
persisted record field-for-field, renders and applies the gateway manifest,
waits for 2/2 ready replicas, and verifies image, service account and
readiness — rolling back automatically on any failure.

**Verification checkpoints:** tenant API success, tenantId issued
(`TNT-*`), persisted applicationId / institution / slug / operator email /
domains exact, manifest digest exact, RS256 token header, gateway image
digest exact, gateway 2/2 ready.

---

## Part 6 — Playbooks

**PB-1 — Add a rail.** Submit a wizard amendment (or written instruction via
the secure channel) naming the rail and scheme. KoreNet declares it in the
tenant record `DECLARED_AWAITING_WIZARD_ENROLMENT`, then enables it at the
next gated ceremony. Never request enablement by ticket alone.

**PB-2 — Add or remove a user.** Individual identities only. Submit via the
secure channel; KoreNet binds the user to the tenant JWT contract. Removal is
effective on propagation — report compromised users immediately.

**PB-3 — Certificate renewal / rotation.** Request rotation ≥30 days before
expiry via the secure channel. Rotation is a coordinated zero-overlap
cutover: the new certificate activates and the old one is revoked in the same
operation — at no point are two client certificates valid simultaneously.

**PB-4 — Incident escalation.** Include your `KN-BANK-` reference, the
correlation ID of the failing call, and UTC timestamps. Severity order:
security event > outage > degradation > question. Channel:
`onboarding@korenet.cloud` during onboarding, ops channel thereafter.

**PB-5 — Universal settlement activation.** The grant activates only at the
gated ceremony (confirmation phrase + PNR preflight + owner signature on the
KoreNet side). Until then treat it as observe-only evidence.

**PB-6 — Suspect credential exposure.** Rotate first, notify second. Revoke
via the secure channel; KoreNet re-issues under PB-3 with zero overlap.

---

## Part 7 — Technical Manual

### 7.1 Topology

Tenant traffic terminates on the `sylvester-gateway` (2 replicas) behind the
KoreNet ingress, which enforces mTLS against `sylvester-mtls-client-ca` and
TLS 1.3. The gateway proxies authenticated calls into the control plane:

| Tenant path | Upstream |
|---|---|
| `/api/banking/` | `korenet-api` `/api/bankconnector/` |
| `/api/rails/` | `korenet-api` `/api/rails/` |
| `/api/settlement/` | `korenet-api` `/api/settlement/` |
| `/api/vector-zulu/` | `korenet-api` `/api/v1/vector-zulu/` |
| `/api/payments/payshap/` | `korenet-api` `/api/v1/payments/payshap/` |
| `/api/tenant/` | `tenant-platform` `/` |
| `/api/settlement-control/` | `koreid-bank-settlement-control` `/` |

### 7.2 Request contract

- `Authorization: Bearer <RS256 JWT>` — iss `https://auth.korenet.cloud`,
  aud `korenet-fleet`. Token material from Key Vault only.
- `X-Kore-LICK-Signature`, `X-Kore-LICK-Timestamp`, `X-Kore-LICK-Nonce` —
  per-tenant HMAC-SHA256 request signing.
- `X-Correlation-ID` — required on every call; echoed end to end. Supply your
  own or the gateway assigns one.
- `X-Tenant-ID: sylvester` — asserted by the gateway; client-supplied values
  are not honoured.

### 7.3 Rails matrix

| Rail ID | Type | Scheme | Direction | State |
|---|---|---|---|---|
| SYLVESTER-ZA-INTRA | Intra book transfer | INTRA_BANK_BOOK_TRANSFER | Bidirectional | Declared — awaiting wizard enrolment |
| SYLVESTER-ZA-EFT | EFT | PASA_EFT | Bidirectional | Declared — awaiting wizard enrolment |
| SYLVESTER-ZA-RTC | Real-time | RTC | Bidirectional | Declared — awaiting wizard enrolment |
| SYLVESTER-ZA-PAYSHAP | Real-time | PayShap | Bidirectional | Declared — awaiting wizard enrolment |
| KORENET-UNIVERSAL-SETTLEMENT | Universal settlement | — | KoreNet → tenant | Grant declared — activation gated |

### 7.4 The intra account

| Field | Value |
|---|---|
| Account ID | `SYLVESTER-INTRA-ZAR-001` |
| Type | INTRA_BANK_BOOK — KoreNet-internal book account |
| Currency | ZAR |
| Holder | `TENANT-SYLVESTER` |
| Rail | `SYLVESTER-ZA-INTRA` (`INTRA_BANK_BOOK_TRANSFER`) |
| State | Declared, unopened — created at provisioning, funded only via activated rails |

The intra account is a ledger account on KoreNet's own books — not an external
bank account. Book transfers between Sylvester tenant accounts post to it
through the `INTRA_BANK_BOOK_TRANSFER` rail once that rail is activated. It
carries no asserted balance today and this pack is not evidence of funds.

### 7.5 Invariants

- No rail transmits while its state is not READY/enabled.
- No credential alias may hold a placeholder value.
- The intra account cannot transmit or hold an asserted balance before
  provisioning and rail activation.
- Universal settlement access is observe-only until the activation ceremony.
- Sandbox or wizard responses never assert settlement, credit or finality.
- Every state-changing operation on the KoreNet side is confirmation-gated,
  PNR-preflighted and audit-evented with your correlation ID.

---

## Part 8 — Operations Manual

**Health checks.** `GET /health` (unauthenticated, mTLS still required at
ingress) returns tenant liveness. Gateway readiness is 2/2 replicas; anything
less is an incident.

**Status & tracking.** Application status:
`https://bank-onboarding.korenet.cloud/status` with your `KN-BANK-` reference.
In-life operational status flows through the ops channel assigned at
activation.

**Change management.** Rail enablement, user changes, credential rotation and
settlement-grant activation are all change-managed: request via the secure
channel, scheduled in a change window, verified against the Part 5 checkpoint
list, rolled back on failure.

**Audit.** Every call is logged with correlation ID, tenant ID and timestamp.
Every state change emits a signed audit event. Disputes are resolved against
the audit log, not recollection.

**Escalation ladder.** Operator → KoreNet onboarding
(`onboarding@korenet.cloud`) → ops bridge → owner. Always quote `KN-BANK-`
reference and correlation ID.

**Limits of this tenant.** No money movement capability exists in the
onboarding surface. Settlement finality requires the separate activation
ceremony. KoreNet book systems are evidence-only, never authoritative —
settlement authority is `config/settlement/settlement-authority.v1.yaml`.

---

## Part 9 — Handbook (Reference)

**Glossary**

- **Wizard** — the bank onboarding portal at `banks.korenet.cloud`; your single
  intake for rails, users and access grants.
- **Gateway** — `sylvester-gateway`, your dedicated mTLS pipeline into KoreNet.
- **Rail** — a named payment channel (e.g. PayShap); always declared before
  enabled, always fail-closed.
- **Intra account** — your KoreNet-internal book account
  (`SYLVESTER-INTRA-ZAR-001`); settles intra-ledger transfers on the
  `INTRA_BANK_BOOK_TRANSFER` rail.
- **Universal settlement** — KoreNet's settlement fabric; granted to you
  read/observe-first, activated by ceremony.
- **LICK** — per-tenant HMAC-SHA256 request signature.
- **PNR preflight** — KoreNet's go/no-go platform gate check.
- **Correlation ID** — end-to-end trace key on every call and audit event.

**Key facts**

| Fact | Value |
|---|---|
| Tenant slug | `sylvester` |
| Application ID | `TENANT-SYLVESTER` |
| Tenant type | Fintech |
| Production host | `https://sylvester.korenet.cloud` |
| Admin host | `https://sylvester-admin.korenet.cloud` |
| Intra account | `SYLVESTER-INTRA-ZAR-001` (ZAR, declared unopened) |
| Wizard | `https://banks.korenet.cloud/` |
| Onboarding runbook | `RB-SYLVESTER-TENANT-ONBOARD-001` |
| Support | `onboarding@korenet.cloud` |
| Reference prefix | `KN-BANK-` |

**Document control.** Version 1.0, issued 2026-11-20. Source of record:
`docs/partners/sylvester/ONBOARDING_PACK_SYLVESTER.md` in the KoreNet
repository. Tenant declaration: `config/tenants/sylvester.yaml`.

---

## Part 10 — Making Payments via the KoreNet API

> **Status: rails disabled.** Every call below is authenticated and reaches
> KoreNet, but no payment rail is enabled for this tenant until the gated
> activation ceremony (Part 5, PB-5) completes and the rail shows
> `enabled: true` in `GET /api/rails/tenant/sylvester`. Until then the gateway
> answers every `/api/payments/payshap/` call with HTTP 503
> `{"error":"RAIL_NOT_ACTIVATED"}`. Never release goods, airtime or
> funds on the strength of a KoreNet response alone — only on your sponsor
> bank's confirmation of the credit.

### 10.1 Before your first payment

1. Gateway provisioned and `GET /health` returns `"tenant":"sylvester"`.
2. Client certificate, tenant JWT and LICK key received over the secure channel
   (see the *Credentials Sheet* in your welcome pack).
3. Rail activation confirmed in writing by KoreNet and visible as enabled in
   `GET /api/rails/tenant/sylvester`.

### 10.2 Every request

```
POST https://sylvester.korenet.cloud/api/payments/payshap/payment
Authorization: Bearer <tenant RS256 JWT>
X-Correlation-ID: <your unique id, e.g. SY-20261120-000001>
X-Kore-LICK-Timestamp: <unix seconds>
X-Kore-LICK-Nonce: <random 128-bit hex>
X-Kore-LICK-Signature: <HMAC-SHA256 with your LICK key over the canonical string defined in your LICK key sheet>
Content-Type: application/json
```

The TLS connection must present your Sylvester client certificate.

### 10.3 PayShap credit push (≤ R3,000)

```json
{
  "senderBic": "<your sponsor bank BIC>",
  "senderAccount": "<your settlement account>",
  "receiverBic": "<beneficiary bank BIC>",
  "receiverAccount": "<beneficiary account>",
  "receiverProxy": "+27XXXXXXXXX",
  "amount": 250.00,
  "reference": "SY-INV-000123"
}
```

Response fields: `koreId`, `txnId`, `uetr`, `status`, `settlementStatus`.
Treat the payment as settled only when `settlementStatus` reports a final
state **and** your sponsor bank confirms the credit.

### 10.4 Other calls

| Purpose | Method + path |
|---|---|
| Request to Pay (pull) | `POST /api/payments/payshap/rtp` |
| Resolve a proxy (mobile/ID/email) | `GET /api/payments/payshap/proxy/resolve?proxyType=MOBILE&proxyValue=%2B27...` |
| Payment status | `GET /api/payments/payshap/transaction/{txnId}` |
| Generate payment QR | `POST /api/payments/payshap/qr/generate` |
| Participating banks | `GET /api/payments/payshap/banks` |
| Your rails and their state | `GET /api/rails/tenant/sylvester` |

### 10.5 Errors and retries

- `401` — missing/expired JWT or failed LICK signature. Refresh and resign.
- `400` — validation failure (e.g. amount above R3,000). Fix and resend.
- `5xx` or an `outcome UNKNOWN` message — **do not retry**. Query the status
  endpoint with the `txnId`/`uetr`, and escalate with the correlation ID.
- Reuse the same `X-Correlation-ID` only when querying, never for a new payment.
