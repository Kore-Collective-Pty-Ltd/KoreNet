# Onboarding Pack — Access Bank South Africa Limited

**Prepared for:** Kore Collective Pty Ltd ("KCPL")
**Counterparty:** Access Bank South Africa Limited ("Access Bank"), SWIFT/BIC **BATHZAJJ**
**Companion document:** [`ENGAGEMENT_LETTER_ACCESS_BANK_SA_2026-08-11.md`](./ENGAGEMENT_LETTER_ACCESS_BANK_SA_2026-08-11.md)
**Status:** Preparation checklist / assembly index. **No relationship, account,
mandate or credential currently exists with Access Bank.** Nothing in this pack
is a payment instruction, a bank-confirmed fact, or proof of funds.

---

## 0. Purpose and honesty rules

This pack is the **account-opening application** for a KCPL corporate
transactional account with Access Bank South Africa, and a request that Access
Bank assign a **dedicated Relationship/Account Manager** to own the KCPL
relationship going forward. It exists so KCPL can assemble, in one controlled
submission, everything Access Bank is expected to ask for during corporate
onboarding — **once Access Bank has responded to the engagement letter and
nominated a secure exchange channel.** It is a working checklist, not a
completed KYC file.

- The primary ask of Access Bank is: open a corporate account for KCPL **and**
  name the Account Manager who will be KCPL's ongoing point of contact for the
  account, mandate changes, and future service requests (§3 item 8).
- Every row below is marked **Available**, **Operator to supply**, or
  **Pending Access Bank confirmation**. Nothing is marked complete unless the
  underlying document or bank confirmation actually exists.
- No password, API secret, private key, PGP private key, token seed, or
  complete certificate is recorded in this pack or transmitted by email/chat.
- No account number, balance, KYC reference, SARS status, or UBO detail is
  invented here. Fields not yet sourced are left as `TBC — operator to supply`.
- This pack does not authorize Access Bank, KCPL, or KoreNet to open an
  account, move funds, or activate any production channel. Account opening
  itself only occurs once Access Bank approves the application through its own
  process.

---

## 1. Entity identification (already established, per engagement letter)

| Field | Value |
|---|---|
| Legal entity | Kore Collective Pty Ltd |
| Registration number | 2020/118214/07 |
| Incorporation | Republic of South Africa, Companies Act 71 of 2008 |
| Primary contact | Bryan Wayne Maiden, CEO |
| Contact email / phone | bryan@korecollective.co.za / +27 73 855 5959 |
| Counterparty | Access Bank South Africa Limited |
| Counterparty SWIFT/BIC | BATHZAJJ |
| Counterparty address | Building No. 3, Inanda Greens Business Park, 54 Wierda Road West, Wierda Valley, Sandton, 2196 |

---

## 2. KYC / FICA document checklist

| Document | Status | Notes |
|---|---|---|
| CIPC company registration (COR14.3 / COR15.1A or current CIPC extract) | Operator to supply | Certified copy required by Access Bank; not attached to first-contact letter |
| Memorandum of Incorporation (MOI) | Operator to supply | |
| Director identification (certified ID/passport, each director) | Operator to supply | Per-director; do not list director personal details in this repo |
| Director proof of residential address (≤3 months) | Operator to supply | |
| Ultimate beneficial ownership (UBO) declaration | Operator to supply | Percentages/identities not fabricated; sourced from KCPL's own register |
| Board resolution authorising account opening and naming signatories | Operator to supply | Form/wording to follow Access Bank's own template once requested |
| SARS tax compliance status (Tax Compliance Status PIN or current SARS letter) | Operator to supply | Must be in the form SARS/Access Bank currently accept |
| Bank references (if requested) | Pending Access Bank confirmation | Only if Access Bank asks for them |
| Proof of business address | Operator to supply | |
| Access Bank's own onboarding/KYC questionnaire | Pending Access Bank confirmation | To be completed in Access Bank's preferred format once supplied |
| Mutual non-disclosure agreement | Pending Access Bank confirmation | KCPL has offered to execute Access Bank's standard NDA before detailed exchange |

**Rule:** nothing in this section is submitted to Access Bank until Access
Bank has (a) acknowledged the engagement letter, and (b) nominated its
authorised secure document/credential exchange channel.

---

## 3. Legal entity, mandate and service-ownership information to request from Access Bank

Once an introductory meeting is agreed, request written confirmation of:

1. The exact KCPL legal entity and registration details Access Bank will
   enroll, and the customer/CIF number once issued.
2. Accounts in scope, currencies, account types, branch identifiers and
   ownership.
3. Authorized signatories, preparers, releasers, administrators and
   segregation-of-duties rules for any file/API payment batch.
4. Services Access Bank will enable: account information, statements,
   beneficiary validation, domestic EFT/RTC/PayShap equivalents, host-to-host,
   bulk payroll, SWIFT, and any cross-border service.
5. Transaction limits, daily limits, dual/multi-authorization rules, cut-off
   times, value-date rules, holiday calendar and sanctions/compliance holds.
6. The Access Bank contract, product schedule and onboarding reference
   governing each enabled channel.
7. The Access Bank team authorized to certify UAT and approve production
   promotion.
8. **Assignment of a named, dedicated Relationship/Account Manager** for
   KCPL, with direct contact details, and confirmation of who is the escalation
   contact when the Account Manager is unavailable.
9. A full briefing, from the assigned Account Manager, on **which Access
   Bank product features KCPL is eligible for**, including but not limited to:
   - **Alliance Banking** (collections and payments) — confirm eligibility for
     a South African corporate technology platform such as KCPL, and if
     eligible, supported payment, collection, remittance and reporting
     capabilities;
   - corporate transactional banking (current/foreign-currency accounts,
     PrimusPlus electronic banking, statement/reporting access);
   - treasury and liquidity management (call, notice, fixed-deposit options);
   - foreign exchange and cross-border payment products;
   - any other product Access Bank considers relevant to KCPL's profile.

   This briefing is requested so KCPL can decide, with the Account Manager,
   which features to formally apply for — this pack does not itself apply for
   Alliance Banking or any other specific product ahead of that briefing.

---

## 4. Technical connectivity information to request from Access Bank

No API base URL, host-to-host endpoint, or credential exists for Access Bank
South Africa in this repository today (`config/banks/` has no Access Bank SA
profile; no connector exists under `korenet_infrastructure/banking_rails/`).
Do not guess or fabricate these. Once Access Bank engages, request:

1. Authoritative sandbox/UAT and production API and OAuth base URLs — bank-
   confirmed only, never guessed.
2. Token endpoint, grant type, scopes, audience, token lifetime and
   clock-skew rules (if API/host-to-host channel is offered).
3. Client ID / client secret / API key issuance procedure, and whether
   mTLS is required (certificate profile, issuing CA, trust chain, SAN
   requirements, renewal/revocation process).
4. If SFTP/managed file transfer is the offered channel: hostname, port,
   SSH host-key fingerprint (via authenticated channel only), authentication
   method, source-IP allowlist requirements, directory layout, file naming
   and format (ISO 20022, BankservAfrica native, CSV), PGP requirements,
   and transport receipt/ACK mechanism.
5. Callback/webhook registration process, signature/mTLS verification method,
   and event/status vocabulary (received, validated, accepted, processing,
   posted, rejected, returned, reversed, cancelled).
6. Statement/ledger sync contract: delivery channel, supported formats
   (camt.052/053/054, MT940/942/910 or Access Bank equivalents), immutable
   reference fields, balance definitions, and reconciliation tolerance.
7. Sandbox test data, certification cases and the production-promotion
   checklist.

**Storage convention once Access Bank issues real credentials** (Key Vault
`koreconfigsa`, following the same pattern used for FNB/Citibank/Morgan
Stanley in [`../../bank-onboarding/README.md`](../../bank-onboarding/README.md)):

| Connector env var (future) | Key Vault secret name (future) |
|---|---|
| `ACCESSBANK_SA_CLIENT_ID` | `ACCESSBANK-SA-CLIENT-ID` |
| `ACCESSBANK_SA_CLIENT_SECRET` | `ACCESSBANK-SA-CLIENT-SECRET` |
| `ACCESSBANK_SA_API_BASE` | *(bank-confirmed only; no default set)* |
| `ACCESSBANK_SA_AUTH_URL` | *(bank-confirmed only; no default set)* |

These names are **proposed**, not provisioned — no such secrets exist in the
vault today, and none should be created until Access Bank actually issues
credentials.

---

## 5. Payroll UAT scope (per engagement letter §2.7)

Sequenced strictly in this order, each step gated on the previous one
completing:

1. Access Bank opens the account and approves the mandate/technical channel.
2. Access Bank completes its own due diligence and accepts a test plan.
3. Access Bank conducts a **supervised, non-value** sandbox/UAT payroll run
   using **synthetic beneficiaries only**.
4. Subject to successful certification, KCPL separately requests an
   authorised **production** payroll run through Access Bank's approved
   channel.

No payroll file, employee data, beneficiary data, account instruction,
amount, value date, or release authority is included in this pack or in the
engagement letter.

---

## 6. Secure exchange rules

- Passwords, API secrets, private keys, PGP private keys, token seeds and
  complete certificates are never sent by ordinary email, chat, or attached
  to this pack.
- Endpoint, public-key/certificate and source-IP information is returned to
  Access Bank only through a mutually authenticated onboarding channel that
  Access Bank itself nominates.
- Record document versions, issue dates, expiry dates, environment
  (UAT vs production), ticket/reference numbers, and the name/role of the
  Access Bank approver for every item exchanged.
- Keep UAT and production credentials, certificates, endpoints, directories,
  accounts and approvals completely separate at all times.

---

## 7. Submission tracking

| Item | Owner | Status | Date |
|---|---|---|---|
| Engagement letter sent to Access Bank | KCPL | Sent 2026-08-11 | 2026-08-11 |
| Access Bank acknowledgement of receipt | Access Bank | Pending | — |
| Secure exchange channel nominated | Access Bank | Pending | — |
| Introductory meeting scheduled | Both | Pending | — |
| Account Manager assigned and named (§3 item 8) | Access Bank | Pending | — |
| Product/feature briefing incl. Alliance Banking (§3 item 9) | Access Bank | Pending | — |
| KYC/FICA pack assembled (§2) | KCPL | Not started | — |
| Account-opening application submitted | KCPL | Not started | — |
| NDA executed | Both | Pending | — |
| Technical requirements confirmed (§4) | Access Bank | Pending | — |
| Payroll UAT plan accepted | Access Bank | Pending | — |

This table is updated as each item genuinely completes. Do not mark an item
complete on the basis of an assumption, a draft, or an unconfirmed verbal
statement.
