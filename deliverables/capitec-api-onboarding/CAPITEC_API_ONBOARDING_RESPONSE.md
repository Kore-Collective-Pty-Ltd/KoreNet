# Capitec Corporate API — Outward EFT Credit Integration
## KoreNet / USETTL Onboarding Response Pack

**Prepared for:** Capitec Bank Limited — Corporate & Business Banking API team
**Prepared by:** KoreNet Collective (Pty) Ltd — Sovereign Settlement Operations
**Date:** 2026-11-18
**Reference:** PMT-CAPITOUS-ZAR100000 / crossing XNG-MWM558BW-1E06F122

---

## 1. Corporate EFT Credit API access — use case

KoreNet operates a bank consortium settlement network (USETTL). Consortium
member deposits are settled on the KoreNet DLT broadcast ledger and must be
delivered to beneficiary business accounts held at Capitec as **outward EFT
credit instructions** from our settlement account.

| Item | Value |
|---|---|
| Use case | Corporate EFT credit (push payments to Capitec business accounts) |
| Initiating party | KoreNet Collective (Pty) Ltd — settlement operator |
| Beneficiary profile | Capitec business account holders (e.g. Capiteus Holdings (Pty) Ltd) |
| Currency | ZAR only |
| Rail | EFT / RTC — no SWIFT required for domestic ZAR |
| Typical instruction | Single-item credit, R10,000 – R500,000 band |
| Volume profile | Low-frequency, high-value settlement credits (not payroll bulk) |
| Direction | KoreNet → Capitec (outward credit only); no debit authority requested |
| Settlement finality | Credit-advice callbacks required to close each settlement |

**Scope requested:** Corporate EFT Credit API — submit payment instruction,
retrieve instruction status, receive settlement confirmation callbacks, and
perform beneficiary account verification. No collections, no debits, no
balance reporting on Capitec customer accounts beyond verification responses.

---

## 2. Outward payment integration documentation

### 2.1 Instruction submission (KoreNet → Capitec)

We will conform to Capitec's published corporate API contract. For planning,
our internal payment object maps 1:1 onto ISO 20022 `pain.001` semantics:

| KoreNet field | ISO 20022 mapping | Example |
|---|---|---|
| `payment_id` | EndToEndId | `PAY-CAPITOUS-ZAR100000-001` |
| `correlation_id` | MsgId / settlement correlation | `XNG-MWM558BW-1E06F122` |
| `amount`, `currency` | InstdAmt | `100000`, `ZAR` |
| `beneficiary_account` | CdtrAcct/Id/Othr | `1055662995` |
| `beneficiary_name` | Cdtr/Nm | `CAPITEUS HOLDINGS (PTY) LTD` |
| `branch_code` | CdtrAgt/MmbId | `450105` |
| `bic` | CdtrAgt/BICFI | `CABLZAJJ` |
| `idempotency_key` | Dedup key | `PAY-CAPITOUS-ZAR100000-001` |

If Capitec's contract uses `pacs.008` or a proprietary JSON schema we will
map accordingly — our settlement engine is format-agnostic at the boundary.

### 2.2 Signature & integrity

Every KoreNet outbound call carries:

- `X-Kore-LICK-Signature` — HMAC-SHA256 over canonical request body
- `X-Kore-LICK-Timestamp`, `X-Kore-LICK-Nonce` — replay protection
- `X-Correlation-Id` — end-to-end correlation (required on all calls)
- Idempotency key — safe retry semantics, first-write-wins

### 2.3 Error & state model

| State | Meaning |
|---|---|
| `ACCEPTED` | Instruction validated and queued |
| `SUBMITTED` | Dispatched to payment rail |
| `BANK_ACCEPTED` | Capitec acknowledged receipt (external proof) |
| `SETTLED` | Funds confirmed applied to beneficiary account |
| `REJECTED` | Declined — reason code required |

A settlement is **not** considered final on our side without a bank-side
acceptance/settlement callback — our ledger reconciliation holds every item
open until external proof arrives.

---

## 3. Sandbox / test environment

| Item | Value |
|---|---|
| Our callback ingress (live) | `https://inward-confirmations.korenet.cloud` |
| Outward API surface | `https://bankconnector.korenet.cloud` |
| TLS | Public CA cert (`*.korenet.cloud`), TLS ≥ 1.2 |
| Bank-side agent node | `capitec-agent-node` — pairing `BAP-CABLZAJJ-KORE-PAYROLL-001` |

**Sandbox connectivity asks:** Capitec sandbox base URL, test credentials,
sandbox beneficiary test accounts, and sandbox callback signing config.
Our side accepts test traffic immediately — the callback surface is live.

**Test scenarios we will run:**
1. EFT credit → bank-accepted → settled callback (happy path)
2. Beneficiary verification (account valid / invalid)
3. Rejected instruction — reason-code propagation
4. Duplicate submission — idempotency behavior
5. Settlement callback signature verification (good/bad signature)

---

## 4. Production API credentials

**What we need Capitec to provision:**

- Production API client identity (client_id + secret, or mTLS client cert)
- OAuth2/token endpoint (if token-based) + scopes
- Production base URL for the Corporate EFT Credit API
- Outbound source IPs/CIDRs for our ingress allowlist (callback calls)

**What we provide:**

| Item | Value |
|---|---|
| Webhook signature scheme | `X-Kore-Signature: sha256=<hmac>` over raw body |
| Webhook secret | Shared out-of-band (Key Vault `ICI_WEBHOOK_SECRET` — never inline) |
| Egress IPs | Static ingress `172.191.98.135` (callback receiver); API egress TBD |
| Contact | Sovereign settlement ops — `sovereign:bryan-maiden` |

We do **not** store Capitec credentials in code or config maps — all secrets
live in Azure Key Vault and are injected as Kubernetes secrets at runtime.

---

## 5. Beneficiary account verification

**First beneficiary (already onboarded to the consortium):**

| Field | Value |
|---|---|
| Account holder | CAPITEUS HOLDINGS (PTY) LTD |
| Registration | 2026/609656/07 |
| Account number | `1055662995` |
| Branch code | `450105` |
| SWIFT/BIC | `CABLZAJJ` |
| Account status | Active (per Capitec account-confirmation letter, DOC-20261031-WA0002) |

**Verification needed:** bank-side account-verification response (name-match +
account-open confirmation) prior to first production instruction. Our
beneficiary registry marks the account `PENDING_VERIFICATION` until your AVS
response arrives — we will not fire an instruction against an unverified
beneficiary.

**Verification contract we accept:** any of `pacs.002`, proprietary JSON AVS
response, or statement-level confirmation via the callback endpoints below.

---

## 6. Payment status & settlement callbacks

**Public callback endpoint (live):**

```
POST https://inward-confirmations.korenet.cloud/api/v1/inward/<channel>
```

### Accepted inbound channels

| Route | Message type | Purpose |
|---|---|---|
| `/api/v1/inward/pacs002` | ISO 20022 pacs.002 | Payment status report (accepted/rejected) |
| `/api/v1/inward/mt910` | SWIFT MT910 | Confirmation of credit |
| `/api/v1/inward/mt900` | SWIFT MT900 | Confirmation of debit |
| `/api/v1/inward/camt054` | camt.054 | Debit/credit notification |
| `/api/v1/inward/mt940` `/mt942` `/mt950` | SWIFT statements | Reconciliation statements |
| `/api/v1/inward/camt053` | camt.053 | Bank statement |
| `/api/v1/inward/bank-api/statement` | Normalised JSON | Bank-API statement extract |
| `/api/v1/inward/mt012` `/mt019` | System ACK | Network-level acknowledgements |

### Normalised bank-API statement contract

```json
{
  "account": "1055662995",
  "statementReference": "STMT-...",
  "bankName": "Capitec Bank",
  "swift": "CABLZAJJ",
  "currency": "ZAR",
  "entries": [{
    "creditDebit": "CRDT",
    "amount": "100000.00",
    "currency": "ZAR",
    "valueDate": "2026-11-18",
    "accountServicerReference": "<bank reference>",
    "narrative": "..."
  }]
}
```

### Callback contract rules

- `X-Kore-Signature: sha256=<hmac>` over the **exact raw body** — verified
  before parsing; unsigned/mis-signed payloads are refused.
- `X-Correlation-Id` echoed in every response.
- Amounts must arrive as **exact decimal strings** — floats are rejected to
  prevent silent precision loss.
- `2xx` = captured; `401` = signature/auth failure; `409` = duplicate;
  `422` = schema/validation failure with reason.
- A statement line is never fabricated on our side — entries without a
  usable amount are rejected, not stored.

---

## 7. First settlement pending

The first live instruction is already staged on our side pending API access:

| Field | Value |
|---|---|
| Crossing | `XNG-MWM558BW-1E06F122` |
| Settlement ref | `SETTLE-PMT-CAPITOUS-ZAR100000-RTN` |
| Amount | `100,000.00 ZAR` |
| Beneficiary | CAPITEUS HOLDINGS (PTY) LTD — `1055662995` |
| Consortium ledger state | `SETTLED` (DLT broadcast); tenant vault credited |
| Awaiting | Bank-side credit via Capitec Corporate EFT Credit API |

---

*Produced by KoreNet Sovereign Settlement Operations — Devin (authorized
delegate), under sovereign signature `sovereign:bryan-maiden` +
`devin-omega777-authority`.*
