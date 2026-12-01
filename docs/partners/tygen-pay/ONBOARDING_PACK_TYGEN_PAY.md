# Onboarding Pack — Tygen Pay (PSP Tenant)

**Prepared for:** Tygen Pay ("the Tenant")
**Counterparty:** Kore Collective Pty Ltd / KoreNet ("KoreNet")
**Tenant ID:** `TENANT-TYGENPAY` (applicationId), slug `tygenpay`
**Status:** DECLARED — provisioning gated on runbook `RB-TYGENPAY-TENANT-ONBOARD-001`
**Honesty rule:** this pack describes declared and intended topology. Nothing in it
is a payment instruction, a bank-confirmed fact, proof of funds, or an assertion of
live settlement. No password, secret, private key, token or complete certificate
appears in this document.

---

## Part 1 — Welcome Letter

Dear Tygen Pay team,

Welcome to KoreNet.

This pack formalises the reciprocal arrangement between our organisations:

- **You bring the rails.** Tygen Pay's full South African bank integration
  (SAMOS RTGS, PASA EFT, RTC real-time clearing and SWIFT) and your US Federal
  approval (Fedwire and ACH) become reachable to KoreNet as enrolled tenant
  rails, through the secure pipeline described in this pack.
- **We bring universal settlement.** KoreNet grants Tygen Pay access to our
  universal settlement capability — a facility your platform does not hold
  today — exercised through your tenant gateway under the settlement authority
  controls described in Part 7.

Your tenant pipeline is a dedicated mTLS gateway at
`https://tygenpay.korenet.cloud`, fronting six rails modules: banking,
messaging, settlement, vector-zulu compatibility, tenant platform and
settlement control. All traffic is authenticated end to end — mutual TLS 1.3,
RS256 JSON Web Tokens and per-tenant LICK request signing — and every request
carries a correlation ID for joint traceability.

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
| 1 | Complete the Bank Onboarding wizard (link below) | Tygen Pay | `KN-BANK-xxxxxxxx` reference |
| 2 | Nominate one technical operator and their email (`operatorEmail`) | Tygen Pay | Registered operator contact |
| 3 | Enrol your rails modules and named users in the wizard | Tygen Pay | Rails + user manifest |
| 4 | Exchange mTLS material over the nominated secure channel | Both | Client cert/key/CA issued |
| 5 | KoreNet provisions the tenant (runbook, Part 5) | KoreNet | Tenant + gateway live |
| 6 | Verify first authenticated call (Part 4) | Both | 200 on `/api/tenant/` |
| 7 | Gated activation ceremony for live rails | Both | Rails enabled |

**Your onboarding wizard:** `https://banks.korenet.cloud/`

- The form captures institution name, licence number, country, contacts and
  required payment rails — select **SWIFT, RTGS, EFT, Fedwire and ACH**, plus
  **RTGS/EFT/REAL_TIME** for the SA set.
- Submission returns a reference in the form `KN-BANK-XXXXXXXX`. Quote it in
  all onboarding correspondence.
- Status endpoint: `https://bank-onboarding.korenet.cloud/status`
- Document upload endpoint: `https://bank-onboarding.korenet.cloud/upload`
- Programme API: `https://bank-onboarding.korenet.cloud/api/onboard`

**What the wizard sets up for you:** your rails module entitlements, your
initial named users and operator contact, and — for KoreNet — bank access
across your enrolled rail set.

---

## Part 3 — Setup Guide

### 3.1 What Tygen Pay provides

| Item | Form | Notes |
|---|---|---|
| Legal entity + licence details | Wizard fields | As per your regulator registration |
| Operator email | Wizard / secure channel | Becomes the tenant's operator of record |
| Named users | Wizard | Individual identities per person — no shared accounts |
| Public endpoint metadata | Secure channel | Bank-confirmed base URLs only; never guessed |
| Test plan sign-off | Secure channel | Required before activation ceremony |

### 3.2 What KoreNet provides

| Item | Form | Notes |
|---|---|---|
| Tenant gateway | `https://tygenpay.korenet.cloud` | mTLS + JWT enforced at ingress |
| Admin domain | `https://tygenpay-admin.korenet.cloud` | Declared; enabled at provisioning |
| mTLS client certificate | Secure exchange only | Issued from `koreconfigsa` objects `tygenpay-mtls-client-*` |
| Tenant JWT contract | Part 7 | Issuer `https://auth.korenet.cloud`, audience `korenet-fleet`, RS256 |
| LICK signing key | Secure exchange only | Per-tenant HMAC-SHA256; headers in Part 7 |

### 3.3 Security prerequisites (non-negotiable)

- TLS 1.3 minimum on every hop; client certificate required at ingress.
- No credential of any kind travels by ordinary email or chat. Certificate and
  key material moves only over the mutually authenticated channel nominated
  during wizard enrolment.
- Secrets live in Azure Key Vault (`koreconfigsa`) or your equivalent vault —
  never in config files, code, or tickets.
- Egress: allowlist `tygenpay.korenet.cloud` (443) from your integration hosts.

---

## Part 4 — Getting Started

**Hour 0–4.** Complete the wizard; record your `KN-BANK-` reference; nominate
your technical operator.

**Hour 4–24.** KoreNet reviews the application, provisions your workload
identity and issues mTLS material; the tenant runbook (Part 5) executes under
its gate. You receive your certificate bundle over the secure channel.

**First verified call.** Once provisioning confirms, from an allowlisted host:

1. Present the client certificate and call `GET https://tygenpay.korenet.cloud/health`
   — expect `{"status":"healthy","tenant":"tygenpay","movesMoney":false}`.
2. Acquire a tenant JWT and call `GET /api/tenant/` — expect an authenticated
   200 with your tenant context.
3. Call `GET /api/rails/` — your enrolled rails modules are listed in
   `DECLARED` state.

**Posture until activation.** Everything reads, nothing transmits. Rails are
visible but disabled; universal settlement is observe-only; no call may
assert settlement, credit or finality until the activation ceremony.

---

## Part 5 — Tenant Runbook

**`RB-TYGENPAY-TENANT-ONBOARD-001`** — the single governed path that provisions
this tenant. It is executed by KoreNet operations only; tenants never run it.

| Contract term | Value |
|---|---|
| Risk | HIGH |
| movesMoney | false |
| setsCustomerVisible | true |
| dryRunByDefault | true |
| failClosed / autoRollback | true / true |
| Gates | PNR preflight + RS256 approval envelope + exact confirmation phrase |

**Inputs** (all required): `applicationId=TENANT-TYGENPAY`,
`institutionName=TygenPay`, `bankSlug=tygenpay`, `operatorEmail`,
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

Tenant traffic terminates on the `tygenpay-gateway` (2 replicas) behind the
KoreNet ingress, which enforces mTLS against `tygenpay-mtls-client-ca` and
TLS 1.3. The gateway proxies authenticated calls into the control plane:

| Tenant path | Upstream |
|---|---|
| `/api/banking/` | `korenet-api` `/api/bankconnector/` |
| `/api/rails/` | `korenet-api` `/api/rails/` |
| `/api/settlement/` | `korenet-api` `/api/settlement/` |
| `/api/vector-zulu/` | `korenet-api` `/api/v1/vector-zulu/` |
| `/api/tenant/` | `tenant-platform` `/` |
| `/api/settlement-control/` | `koreid-bank-settlement-control` `/` |

### 7.2 Request contract

- `Authorization: Bearer <RS256 JWT>` — iss `https://auth.korenet.cloud`,
  aud `korenet-fleet`. Token material from Key Vault only.
- `X-Kore-LICK-Signature`, `X-Kore-LICK-Timestamp`, `X-Kore-LICK-Nonce` —
  per-tenant HMAC-SHA256 request signing.
- `X-Correlation-ID` — required on every call; echoed end to end. Supply your
  own or the gateway assigns one.
- `X-Tenant-ID: tygenpay` — asserted by the gateway; client-supplied values
  are not honoured.

### 7.3 Rails matrix

| Rail ID | Type | Scheme | Direction | State |
|---|---|---|---|---|
| TYGENPAY-ZA-RTGS | RTGS | SAMOS | Bidirectional | Declared — awaiting wizard enrolment |
| TYGENPAY-ZA-EFT | EFT | PASA_EFT | Bidirectional | Declared — awaiting wizard enrolment |
| TYGENPAY-ZA-RTC | Real-time | RTC | Bidirectional | Declared — awaiting wizard enrolment |
| TYGENPAY-SWIFT | SWIFT | ISO 20022 | Bidirectional | Declared — awaiting wizard enrolment |
| TYGENPAY-US-FEDWIRE | Fedwire | — | Bidirectional | Declared — awaiting wizard enrolment |
| TYGENPAY-US-ACH | ACH | — | Bidirectional | Declared — awaiting wizard enrolment |
| KORENET-UNIVERSAL-SETTLEMENT | Universal settlement | — | KoreNet → tenant | Grant declared — activation gated |

### 7.4 Invariants

- No rail transmits while its state is not READY/enabled.
- No credential alias may hold a placeholder value.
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
ceremony. KoreNet bank systems are evidence-only, never authoritative —
settlement authority is `config/settlement/settlement-authority.v1.yaml`.

---

## Part 9 — Handbook (Reference)

**Glossary**

- **Wizard** — the bank onboarding portal at `banks.korenet.cloud`; your single
  intake for rails, users and bank-access grants.
- **Gateway** — `tygenpay-gateway`, your dedicated mTLS pipeline into KoreNet.
- **Rail** — a named payment channel (e.g. SAMOS RTGS); always declared before
  enabled, always fail-closed.
- **Universal settlement** — KoreNet's settlement fabric; granted to you
  read/observe-first, activated by ceremony.
- **LICK** — per-tenant HMAC-SHA256 request signature.
- **PNR preflight** — KoreNet's go/no-go platform gate check.
- **Correlation ID** — end-to-end trace key on every call and audit event.

**Key facts**

| Fact | Value |
|---|---|
| Tenant slug | `tygenpay` |
| Application ID | `TENANT-TYGENPAY` |
| Production host | `https://tygenpay.korenet.cloud` |
| Admin host | `https://tygenpay-admin.korenet.cloud` |
| Wizard | `https://banks.korenet.cloud/` |
| Onboarding runbook | `RB-TYGENPAY-TENANT-ONBOARD-001` |
| Support | `onboarding@korenet.cloud` |
| Reference prefix | `KN-BANK-` |

**Document control.** Version 1.0, issued 2026-10-24. Source of record:
`docs/partners/tygen-pay/ONBOARDING_PACK_TYGEN_PAY.md` in the KoreNet
repository. Tenant declaration: `config/tenants/tygenpay.yaml`.
