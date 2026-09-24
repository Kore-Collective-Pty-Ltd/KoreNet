<!-- KoreNation · Kore Collective (Pty) Ltd -->

# Annex 03 — Technical, Onboarding and Contract Annex

**KoreNation** — a Kore Collective (Pty) Ltd platform
**Reference:** KRN-OM-TECH-20260923-001
**Operating mode:** OMEGA_FULL · OmegaFinal
**Status:** DRAFT — no connectivity requested or provisioned by this document.

---

## 1. Scope

This annex covers four things the Bank and the Central Bank will ask about:

1. Online / remote onboarding — what is available and what is not (§2)
2. Technical connectivity — transport, credentials, feeds (§3)
3. The ACK taxonomy — what each acknowledgement does and does not mean (§4)
4. Contracts to be signed, and permissions to be granted (§5, §6)

Nothing here requests activation. Per the existing
[bank onboarding template](../../bank-onboarding/2026-09-04/KORENET_BANK_ONBOARDING_MINIMAL_INFO_TEMPLATE_20260904.md),
recording connectivity information is a prerequisite step and is **not** an
authorisation to activate, issue credentials or move funds.

---

## 2. Onboarding route

### 2.1 Questions for the Bank

| # | Question |
|---|---|
| 2.1.1 | Is remote/online onboarding available to a **non-resident** corporate? |
| 2.1.2 | If yes, what is the portal URL, and is it the Bank's own domain? |
| 2.1.3 | Must an authorised signatory attend in Muscat in person, and at which stage? |
| 2.1.4 | Are documents uploaded, couriered, or both? |
| 2.1.5 | Are apostille and Arabic translation required, and for which documents? |
| 2.1.6 | Is video KYC / liveness verification accepted for signatories? |
| 2.1.7 | What is the case-tracking mechanism and reference format? |
| 2.1.8 | Is there a sandbox/UAT environment separate from production? |

### 2.2 Sequence once the portal is available

| Step | Action | Artefact |
|---|---|---|
| 1 | Register the corporate and obtain a case reference | Case ID |
| 2 | Upload F-1, F-2, F-3, F-4 with certified attachments | Upload receipts |
| 3 | Bank raises queries | Query log |
| 4 | Signatory identity verification (in person or video) | Verification record |
| 5 | Bank CDD/EDD decision | Written decision |
| 6 | Account opened; IBAN issued | F-6 completed |
| 7 | Payment mandate executed | Mandate reference |
| 8 | Channel credentials issued via the Bank's secure exchange | Credential receipt |

> **Credential handling.** Client secrets, API keys, certificates and token seeds are
> never sent by email or chat, never stored in ticketing systems, and never held in
> plaintext. They go directly into Azure Key Vault and are referenced by Workload
> Identity. This is a standing KoreNet control, not a preference.

---

## 3. Technical connectivity

### 3.1 Three items unblock a connection

| # | Item | What we need from the Bank |
|---|---|---|
| **1** | **Transport trust** | Either a Bank-issued mTLS certificate (profile, issuing CA, full chain, subject/SAN, key algorithm and size, renewal and revocation), **or** the Bank's written approval of a source-IP allowlist referencing a ticket number and naming our exact egress addresses. A self-declared network document is not sufficient. |
| **2** | **Channel credentials** | Client ID, client secret or API key, base URL, token endpoint, grant type, scopes, token lifetime — issued through the Bank's own secure exchange channel. |
| **3** | **Confirmation and statement feed** | The mechanism the Bank uses to confirm status back to us: API callback, webhook, or file feed (SFTP). Including the exact schema, field mapping, and the **status/reason-code catalogue** with the meaning of each code. |

### 3.2 Statement and advice formats accepted

| Format | Use |
|---|---|
| `MT940` | End-of-day statement |
| `MT942` | Intraday statement |
| `MT950` | Simple statement |
| `camt.053` | ISO 20022 end-of-day |
| `camt.052` | ISO 20022 intraday |
| `camt.054` | Debit/credit notification |
| `pain.002` | Payment status report — **status only, never a credit** |

### 3.3 KoreNet-side state — declared honestly

So the Bank's technical team is not misled about our readiness:

| Component | State as at 2026-09-23 |
|---|---|
| Registered bank profiles in the posting adapter | `CEKOSKBX`, `FIRNZAJJ`, `SBZAZAJJ` |
| `BSHROMRU` (Sohar) registered? | **No** |
| Callback secret `BANK_NODE_CALLBACK_SECRET_BSHROMRU` | **Not provisioned** |
| `bank-node` container image in the registry | **Does not exist** |
| `bank-node` manifest | Staged, never applied; image is a placeholder |
| `universal-settlement` service | Deployed and healthy |
| Bank "edge" services in the cluster | 55 deployments, all stock `nginx:1.27-alpine` — no connector layer |

**Consequence.** Until a `BSHROMRU` profile and callback secret exist and the
`bank-node` image is built, reconciliation with Sohar would be **manual**, against
statements. That is workable for a first transfer and is the honest position. Adding
the bank is a profile entry plus a secret — it is not 55 adapters and not a new
connector.

### 3.4 Security posture offered

| Control | Position |
|---|---|
| Transport | TLS 1.3, mutual TLS where the Bank issues certificates |
| Credential storage | Azure Key Vault, Workload Identity; never inline |
| Message authentication | HMAC-SHA256 over the raw request body |
| Replay protection | Nonce plus timestamp window |
| Least privilege | Per-service managed identity, scoped to the minimum required |
| Audit | Structured JSON, correlation ID on every call, immutable trail |
| Data residency | To be agreed in writing — see §5.4 |

---

## 4. ACK taxonomy — what each acknowledgement means

The single most common failure in cross-border settlement is treating an early ACK as
settlement. These are six different events.

| Class | Typical carrier | Means | Creates a balance? |
|---|---|---|---|
| **RECEIPT** | HTTP 202, SFTP control file | The Bank has the file or instruction | **No** |
| **VALIDATION** | `pain.002` `ACTC`/`ACCP` | The instruction is well-formed | **No** |
| **ACCEPTANCE** | `pain.002` `ACSP` | Accepted for processing | **No** |
| **SETTLEMENT** | `MT103` + `camt.053` entry | Value has moved and is on an authenticated statement | **Yes** |
| **REJECTION** | `pain.002` `RJCT` | Refused; reason code applies | No |
| **RETURN** | `camt.054` / `MT103` return | Funds returned after the fact | No — reverse |

### 4.1 The rule

> A credit may be posted to the KoreNet ledger **only** from a SETTLEMENT-class ACK
> corroborated by an authenticated statement entry. Everything above it in the chain
> is progress information.

This is enforced in code, not merely documented: the posting adapter refuses to set
`funds_credited` from a `pain.002`, refuses unbalanced postings, refuses float
amounts, and derives the evidence from the receiving node's own outcome so a caller
cannot assert `signature_verified` for itself.

### 4.2 What we ask the Bank to supply

| # | Item |
|---|---|
| 4.2.1 | The complete status/reason-code catalogue, with the class of each code per the table above |
| 4.2.2 | Which message carries SETTLEMENT for this corridor |
| 4.2.3 | Whether a `pain.002` is ever issued post-settlement, and how to distinguish it |
| 4.2.4 | Return and recall handling, and the window for each |
| 4.2.5 | Sample messages for every class, in the Bank's own format |

---

## 5. Contracts to be signed

| # | Instrument | Parties | Whose paper | Note |
|---|---|---|---|---|
| 5.1 | Account opening agreement / general terms | KCPL ↔ Bank | Bank | |
| 5.2 | **Payment mandate and signatory authority** | KCPL ↔ Bank | Bank | **The only instrument that authorises a debit** |
| 5.3 | Host-to-host / API channel agreement | KCPL ↔ Bank | Bank | Only if a technical channel is used |
| 5.4 | Data processing and confidentiality agreement | KCPL ↔ Bank | Either | Cross-border data flows; residency statement |
| 5.5 | Vault-as-subledger attribution permission | KCPL ↔ Bank | KCPL (F-7) | Attribution only |
| 5.6 | Digital asset settlement addendum | KCPL ↔ Bank ↔ VASP | KCPL (F-8) | Only if CBO permits |
| 5.7 | Attorney trust engagement letter | KCPL ↔ firm | Firm | Only on the IOLTA route |
| 5.8 | Escrow agreement | As applicable | Bank/escrow agent | If required |
| 5.9 | Non-disclosure agreement | KCPL ↔ Bank | Either | Usually first |

---

## 6. Permissions register

### 6.1 Permissions we must obtain

| # | Permission | Grantor | Blocking? |
|---|---|---|---|
| 6.1.1 | Acceptance of a non-resident corporate relationship | Bank | Yes |
| 6.1.2 | CDD / EDD clearance | Bank compliance | Yes |
| 6.1.3 | Sanctions, PEP and adverse-media clearance | Bank compliance | Yes |
| 6.1.4 | Payment mandate | Bank | Yes |
| 6.1.5 | Beneficiary registration + cooling-off | Bank | Yes |
| 6.1.6 | CBO no-objection for outward transfer | Central Bank | Yes |
| 6.1.7 | Exchange-control clearance | Central Bank | Yes if applicable |
| 6.1.8 | USD correspondent acceptance | Correspondent bank | Yes for USD |
| 6.1.9 | Third-party / attorney-trust acceptance | Bank compliance | Only on Option 2 |
| 6.1.10 | Virtual-asset permission | Central Bank | Only for T-2 — **expected refusal** |
| 6.1.11 | Tax / zakat clearance | Ministry of Finance | As determined |
| 6.1.12 | Channel credentials + transport trust | Bank | For automation only |

### 6.2 Permissions we must grant

| # | Permission | Grantee | Instrument |
|---|---|---|---|
| 6.2.1 | Consent to ongoing sanctions and AML screening | Bank + correspondents | F-4 Part E |
| 6.2.2 | Consent to share KYC with correspondents and regulators | Bank | F-4 Part E |
| 6.2.3 | Consent to cross-border processing of personal data | Bank | §5.4 agreement |
| 6.2.4 | Authority for named signatories to instruct | Signatories | F-3 + board resolution |
| 6.2.5 | Audit and inspection rights | Bank / regulator | §5.1 terms |

### 6.3 Internal KCPL authorisations — not for the Bank

| # | Control | Required before |
|---|---|---|
| 6.3.1 | Board resolution authorising the relationship and the value band | Application |
| 6.3.2 | Delegated-authority matrix covering USD 500m | Any instruction |
| 6.3.3 | Maker-checker separation, enforced | Any instruction |
| 6.3.4 | Independent compliance countersignature on F-4 | Submission |
| 6.3.5 | `BSHROMRU` profile + callback secret provisioned | Automated reconciliation |
| 6.3.6 | Runbook confirmation + PNR preflight for any ledger state change | Any posting |

---

## 7. What this annex does not do

- It does not request activation of any channel.
- It does not authorise credential issuance.
- It does not instruct a payment.
- It does not assert that KoreNet is connected to Sohar International Bank, because
  it is not.
