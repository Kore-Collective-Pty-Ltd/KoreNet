# Japan SMBC USD 300T Distribution and Active-Balance Process Brief

**Date:** 2026-12-18  
**Owner-clarified scope:** total package **USD 300,000,000,000,000 (USD 300T)**.  
**Current operational status:** internal KoreNet/Node Desk records exist, but **no part of the USD 300T is proven as an active, spendable SMBC bank-core balance**.

> Important truth boundary: this brief does **not** claim that SMBC has credited any beneficiary or that funds are available. It explains the required distribution, the present evidence gap, and the exact controls needed before any balance can be marked active.

---

## 1. Corrected distribution scope

The total Japan package is **USD 300T**, not a single USD 100T movement.

| Leg | Intended receiving account | Intended amount | Current account status | Interpretation used in this brief |
|---|---:|---:|---|---|
| 1 | Koichi Tsuda — SMBC branch 226, account `226-****7429` | USD 100T | Existing owner-declared account; bank verification still required | First existing SMBC account |
| 2 | Marine Foundation — SMBC Head Office branch 200, account ending `8061` | USD 100T | Existing owner/counterparty-declared account; independent bank verification still required | Second existing SMBC account |
| 3 | Kore Collective account **to be opened at SMBC** | USD 100T | Not yet opened / no bank-issued account coordinates evidenced | Cannot receive or activate funds until account opening is complete |

**Owner-confirmed scope, 2026-12-18:** “each account at SMBC” means the two SMBC accounts currently visible in the estate records — **Koichi Tsuda** and **Marine Foundation** — and the third USD 100T allocation is for the **Kore Collective account to be opened**.

The working owner-confirmed onboarding target is therefore a Kore Collective account at SMBC, subject to actual bank approval, account opening, and bank-originated verification. It becomes a third SMBC receiving account only when SMBC issues valid account coordinates and confirms ownership/capability.

---

## 2. Executive answer

The package must be treated as **three separate USD 100T activation tracks**, not one merged balance and not a reusable approval.

Before any leg can become active:

1. The allocation/register/runbook scope must be corrected to the owner-stated **3 x USD 100T** distribution.
2. Because of the transaction size, the exceptional verification gate applies: the **Bank of Japan must contact two authorised SMBC bank officers** and confirm the transaction through independent bank channels.
3. There must be a **written Ministry of Finance letter supporting the transaction**, verified as authentic.
4. SMBC must provide bank-originated evidence for each account: existence, ownership, currency capability, compliance clearance, acceptance, and finally credit/available-balance confirmation.
5. The Kore Collective leg cannot move at all until the Kore Collective account is actually opened and bank-verified.

Internal Node Desk `SETTLED` states are **not active-balance evidence**. They are internal ledger/crossing records only.

---

## 3. Process flow diagram

```mermaid
flowchart TD
    T[Japan package<br/>TOTAL USD 300T] --> D{Three distinct<br/>USD 100T allocation tracks}

    D --> A1[Track 1 — Koichi Tsuda<br/>SMBC branch 226<br/>account 226-****7429<br/>USD 100T]
    D --> A2[Track 2 — Marine Foundation<br/>SMBC Head Office branch 200<br/>account ending 8061<br/>USD 100T]
    D --> A3[Track 3 — Kore Collective<br/>account to be opened<br/>USD 100T]

    A3 --> OA[Open Kore Collective account<br/>obtain bank-issued account confirmation]
    OA --> V3[Verify newly opened account ownership<br/>USD capability<br/>KYC / AML / sanctions]

    A1 --> V1[Verify account ownership<br/>USD capability<br/>KYC / AML / sanctions]
    A2 --> V2[Verify account ownership<br/>USD capability<br/>KYC / AML / sanctions]
    V1 --> G
    V2 --> G
    V3 --> G

    subgraph RG[Exceptional-size verification gate — applies to the full 300T package]
        B1[Bank of Japan contacts<br/>SMBC Officer 1]
        B2[Bank of Japan contacts<br/>SMBC Officer 2]
        B3[Both officers confirm<br/>total 300T package and each 100T account leg]
        M1[Ministry of Finance<br/>written support letter]
        M2[Independent authenticity verification<br/>of officer confirmations + MoF letter]
    end

    B1 --> B3
    B2 --> B3
    B3 --> M2
    M1 --> M2
    M2 --> G{All external evidence<br/>complete and reconciled?}

    G -- No --> FC[FAIL CLOSED<br/>not active / not spendable]
    G -- Yes --> GOV[Governed KoreNet release<br/>corrected allocation register + runbook<br/>RS256 approval + PNR + exact phrase]
    GOV --> CORE[SMBC production bank-core posting<br/>separate credit per account]
    CORE --> EV[SMBC credit advice / statement line<br/>available-balance confirmation per account]
    EV --> ACT[ACTIVE BALANCE<br/>per account, reconciled and evidence-archived]
```

### Plain-language reading

- The package is **one total economic envelope** but must settle as **three distinct account-level credits**.
- The two existing SMBC account tracks can proceed through verification now.
- The Kore Collective track is blocked at step zero until the account is opened and verified.
- BOJ/two-officer confirmation and the Ministry of Finance letter are verification gates, not payment rails.
- Even after those gates are satisfied, the balance is active only when SMBC bank-core evidence shows the credit and available balance for the relevant account.

---

## 4. Why the current records do not yet match the corrected 300T scope

The existing repository and Node Desk records were written around earlier allocation shapes:

| Existing record shape | What it says | Why it is not enough for the corrected 300T package |
|---|---|---|
| ALLOC-212 / ALLOC-213 | Two distinct USD 100T escrows for the Imperial Family in Japan / Koichi Tsuda SMBC structure | This accounts for USD 200T but does not by itself map one USD 100T leg to Marine Foundation and one USD 100T leg to Kore Collective |
| ALLOC-210 / ALLOC-211 | Marine Foundation / Marine Corporation Japan at USD 45T each, total USD 90T | This is USD 10T short of the now-stated USD 100T Marine/SMBC account leg and uses a different allocation structure |
| Node Desk ALLOC-212 release/reshape records | Internal USD 100T escrow-release and nostro/FFC records toward Koichi Tsuda | Internal only; no external SMBC active-balance proof |
| 2026-12-12 remainder sweep | Internal record states USD 101T remainder sweep toward the corrected Koichi account | Exceeds the original USD 100T scope and must be reconciled before use in any external representation |
| Kore Collective account | No bank-issued opened-account evidence found in the reviewed Japan/SMBC records | Cannot support a receiving or active-balance claim |

Therefore the correct operational conclusion is:

> **The current internal estate does not yet evidence the owner-stated 3 x USD 100T distribution. The allocation register, runbook scope, evidence pack, and approvals must be corrected/rebound before any external activation is attempted.**

---

## 5. Why the size forces BOJ, two SMBC officers, and Ministry of Finance evidence

The SMBC bank profile’s normal automated controls are far below even one USD 100T leg:

- normal single-transaction monitoring limit: **USD 500,000,000**;
- automated API maximum: **USD 999,999,999**;
- SWIFT/RTGS/host-to-host configured maximum: **USD 999,999,999,999**;
- each account leg here: **USD 100,000,000,000,000**;
- total package: **USD 300,000,000,000,000**.

This is orders of magnitude beyond normal payment-rail capacity. The system therefore requires exceptional manual verification:

| Required control | Purpose | Required evidence |
|---|---|---|
| Bank of Japan contact with SMBC officer 1 | Independent central-bank/bank-channel confirmation of the exceptional transaction | Dated contact record, officer identity, confirmation of total package and per-account legs |
| Bank of Japan contact with SMBC officer 2 | Satisfies the 2-of-N officer control and prevents single-officer failure or impersonation | Separate dated contact record and independent officer confirmation |
| Written Ministry of Finance letter | Sovereign/regulatory support for legitimacy and provenance | Signed/stamped MoF letter, verified through an official channel |
| SMBC bank-core confirmation | Proves SMBC itself recognises and can post the credits | Bank-originated acceptance, credit advice, statement lines, or authenticated bank-core responses |

The officer confirmation should explicitly reference:

- total package amount: **USD 300T**;
- each beneficiary/account leg: **3 x USD 100T**;
- beneficiary names and masked account references;
- allocation/runbook references once corrected;
- source-of-funds / escrow-release purpose;
- confirmation that the bank understands the exceptional size and approves progression to bank-core posting review.

The currently recorded SMBC officer is **Ms. Kudo Teiko, Director and Deputy President**, but her verification/contact evidence remains incomplete in the repository records. The second officer must be nominated and confirmed by SMBC. No second-officer evidence is presently recorded.

This is an operational control requirement for this exceptional flow. It should not be represented as legal advice or as a public statement of Japanese banking law unless separately validated by counsel or the relevant authorities.

---

## 6. Exact requirements before each USD 100T leg can become active

### Track 1 — Koichi Tsuda SMBC account

- [ ] SMBC confirms account existence and ownership by Koichi Tsuda.
- [ ] SMBC confirms branch 226 / account `226-****7429` is the correct active receiving account.
- [ ] SMBC confirms USD receipt and holding capability.
- [ ] KYC, AML, sanctions, and source-of-funds screening complete.
- [ ] Branch-225 reversal and branch-226 correction fully reconciled.
- [ ] Officer 1 and officer 2 confirmations obtained through Bank of Japan contact.
- [ ] Ministry of Finance written support letter verified.
- [ ] Final SMBC credit advice/statement line/available-balance evidence received.

### Track 2 — Marine Foundation SMBC account

- [ ] SMBC confirms the exact Marine Foundation receiving account and ownership.
- [ ] SMBC confirms Head Office branch 200 / account ending `8061`, or issues corrected bank-confirmed coordinates.
- [ ] SMBC confirms USD receipt and holding capability.
- [ ] Beneficiary KYC/AML/sanctions evidence independently verified.
- [ ] Existing USD 90T allocation evidence reconciled against the corrected USD 100T target.
- [ ] Officer 1 and officer 2 confirmations obtained through Bank of Japan contact.
- [ ] Ministry of Finance written support letter verified.
- [ ] Final SMBC credit advice/statement line/available-balance evidence received.

### Track 3 — Kore Collective account to be opened

- [ ] SMBC selected as target bank per owner instruction; SMBC acceptance still required.
- [ ] Kore Collective account opened by SMBC.
- [ ] Bank-issued account confirmation received.
- [ ] Account ownership exactly matches Kore Collective.
- [ ] Account currency/USD capability confirmed.
- [ ] KYC/AML/sanctions and corporate authority documents completed.
- [ ] Account is paired/registered only after bank evidence exists.
- [ ] Officer/regulatory verification completed because the account is intended to be at SMBC within the Japan package control scope.
- [ ] Final bank credit advice/statement line/available-balance evidence received.

**Hard blocker:** no payment, escrow release, or active-balance representation should occur for the Kore Collective leg before the account exists and is bank-verified.

**Onboarding initiation update, 2026-12-18:** the initial SMBC corporate account-opening and H2H/API onboarding request was sent from `acbops@korenet.cloud` to `SMBC_globalinfo@rn.smbc.co.jp` at `2026-12-18T11:57:32.146Z`, correlation ID `5e1fd368-524c-4710-8b59-a5de082c8dd8`. This is initiation evidence only; SMBC has not yet confirmed eligibility, opened the account, issued coordinates, or verified anything. Case tracker: `config/onboarding/kore-collective-smbc-account-opening-case.v1.yaml`.

---

## 7. Shared governance requirements before any activation action

These controls apply to every leg and must be parameter-bound to the corrected 300T distribution:

- [ ] Allocation register amended/sealed for the exact **3 x USD 100T** distribution.
- [ ] Each leg has a distinct beneficiary/account mapping; no merged or ambiguous escrow representation.
- [ ] The legacy ALLOC-210/211/212/213 discrepancies are reconciled or explicitly superseded.
- [ ] The USD 101T remainder record is reconciled before inclusion in any evidence pack.
- [ ] A beneficiary-release/active-balance runbook is registered end-to-end for each track, or one runbook explicitly enumerates all three tracks separately.
- [ ] Source-vault/escrow reservation succeeds before any instruction dispatch.
- [ ] Parameter-bound RS256 approval envelope exists for the exact amount, currency, beneficiary, account, allocation, and reference.
- [ ] Required maker/checker or dual approval is complete.
- [ ] PNR is armed and the owner kill-switch is clear.
- [ ] Exact confirmation phrase for the final registered runbook is supplied by the authorised human operator.
- [ ] No old USD 100T-only approval is reused for the USD 300T package.
- [ ] No approval is reused if scope changes, account coordinates change, or the Kore Collective account bank/branch differs from the approved parameter set.

---

## 8. Final activation evidence required

A leg can be marked active only after all of the following exist **for that specific account**:

1. bank-originated acceptance of the instruction/release;
2. bank-core posting evidence or equivalent authenticated bank response;
3. bank credit advice or statement line;
4. available-balance confirmation;
5. exact reconciliation of amount, currency, beneficiary, branch/account, value date, allocation reference, and transaction reference/TRN;
6. archived evidence pack with hash/seal references.

A transport acknowledgement, internal Node Desk crossing, internal ledger entry, or agent-node health response is **not** sufficient.

---

## 9. Minimum evidence pack

The activation pack should be indexed by leg and include:

1. Corrected/sealed allocation register showing the full USD 300T distribution.
2. Beneficiary/account evidence for Koichi Tsuda and Marine Foundation.
3. Account-opening evidence for the new Kore Collective account.
4. SMBC pairing manifest `BAP-SMBCJPJT-KORE-TREASURY-JP-001`.
5. BOJ pairing manifest `BAP-BOJPJPJT-KORE-CENTRAL-JP-001`.
6. SMBC officer 1 and officer 2 identity evidence.
7. Bank of Japan contact log or written confirmation showing both officers were contacted.
8. Written officer confirmations covering the full USD 300T and each USD 100T account leg.
9. Ministry of Finance written support letter and authenticity verification.
10. SMBC bank-originated acceptance and bank-core connectivity evidence.
11. Corrected branch/account reconciliation evidence.
12. Final per-account credit advice, statement line, and available-balance confirmation.
13. Governance approval envelope, runbook ID, confirmation event, PNR/kill-switch state, and operator identity.

---

## 10. Current evidence sources reviewed

Repository records reviewed:

- `config/runbooks/rb-csrb-smbc-joint-escrow-delivery-001.yaml`
- `config/runbooks/specs/rb-csrb-smbc-joint-escrow-alloc212-1t-001.spec.yaml`
- `config/runbooks/specs/rb-csrb-marine-alloc210-smbc-001.spec.yaml`
- `config/vaults/smbc-koichi-joint-escrow-vault-pairing.yaml`
- `config/vaults/smbc-marine-csrb-vault-declaration.yaml`
- `config/vaults/boj-central-bank-master-vault-declaration.yaml`
- `config/accounts/beneficiaries/smbc-2265267429-koichi-tsuda.yaml`
- `config/beneficiaries/koichi-tsuda-smbc.yaml`
- `config/beneficiaries/marine-corporation-japan.yaml`
- `config/banks/smbc.yaml`
- `config/banks/boj.yaml`
- `config/usettl/pairing-manifests/smbc.json`
- `config/usettl/pairing-manifests/boj.json`
- `docs/correspondence/2026-12-18-smbc-kore-collective-account-opening-request.md`
- `config/onboarding/kore-collective-smbc-account-opening-case.v1.yaml`

Live Node Desk reads used for current status:

- `nodedesk.status` — provenance `LOCAL_IMPLEMENTATION`, `fabricated:false`, at `2026-12-18T05:59:41.958Z`
- `nodedesk.usettl_member` for `smbc` — provenance `LOCAL_IMPLEMENTATION`, `fabricated:false`, at `2026-12-18T05:59:41.980Z`
- `nodedesk.usettl_member` for `boj` — provenance `LOCAL_IMPLEMENTATION`, `fabricated:false`, at `2026-12-18T05:59:42.002Z`
- `nodedesk.crossing_status` for `XNG-MXH8UFKP-B61F5990` — provenance `LOCAL_IMPLEMENTATION`, `fabricated:false`, at `2026-12-18T05:59:45.584Z`
- `nodedesk.ledger_read` for `smbc` — provenance `LOCAL_IMPLEMENTATION`, `fabricated:false`, at `2026-12-18T06:07:34.947Z`
- `nodedesk.crossing_status` for `XNG-MXK4BWIG-CD9B3E07` — provenance `LOCAL_IMPLEMENTATION`, `fabricated:false`, at `2026-12-18T06:07:39.109Z`

---

## 11. Bottom line

The corrected package is **USD 300T total**:

- **USD 100T to the Koichi Tsuda SMBC account**;
- **USD 100T to the Marine Foundation SMBC account**;
- **USD 100T to a Kore Collective account still to be opened at SMBC**.

No leg is currently proven active/spendable. The Kore Collective leg cannot move until the account exists. The first two legs still require external bank-core evidence. For the full package, the decisive activation gate is:

> **BOJ-verified contact with two authorised SMBC officers + written Ministry of Finance support + corrected 3 x 100T allocation/runbook scope + per-account SMBC verification + final bank-core credit and available-balance evidence.**

Until those are present, every leg remains **FAIL CLOSED — NOT ACTIVE / NOT SPENDABLE**.
