# Bank Permission: Common Account Access

**Document reference:** KRN-BANK-COMMON-ACCOUNT-ACCESS-PERMISSION-20260904-001
**Prepared:** 4 September 2026
**Bank:** [Bank legal name]
**KCPL entity:** [Correct Kore Collective legal entity]
**Status:** Advisory sample requiring bank, KCPL and legal approval

This document is a sample authorization only. It grants no access until completed, approved
under each party's internal authority process, and signed by authorized human signatories.
It does not open an account, create a deposit, acknowledge receipt of funds, evidence a bank
balance, or authorize any placement, withdrawal, payment, transfer or settlement.

**This is a read-access instrument.** It is distinct from, and does not replace, the Vault
Common-Account Subledger Permission (KRN-BANK-VAULT-SUBLEDGER-PERMISSION-20260826-001),
which governs how bank-confirmed entries may be attributed to a vault. Either may be signed
without the other. This document is self-contained and does not depend on any accompanying
pack.

## 1. Parties

- **Bank:** [Full legal name, registration, regulator and jurisdiction] (the **Bank**).
- **KCPL:** [Correct Kore Collective entity, registration and jurisdiction] (**KCPL**).

| Field | Agreed value |
| --- | --- |
| Common account legal holder | |
| Common account masked identifier / IBAN | |
| Account currency or currencies | |
| Account-holding branch | |
| Governing account agreement | |
| Account holder's relationship to KCPL | |
| Effective date | |
| Review/expiry date | |

Where the common account holder is not KCPL, the holder must countersign at section 14.

## 2. Permission granted

Subject to the governing account agreements and applicable law, the Bank permits KCPL to
receive **read-only access** to the identified common account.

The permission is limited to retrieving and viewing:

- Account balances, including current, available, cleared and uncleared where the Bank
  distinguishes them.
- Transaction detail, entry narratives and bank references.
- Periodic and intra-day statements.
- Credit, debit, return, reversal and rejection advices.
- Holds, blocks, encumbrances and restriction markers the Bank elects to expose.
- Value-date, posting-date and finality indicators.

The Bank determines which of the above its systems expose. Any field not delivered by the
Bank is treated as unavailable and must not be inferred, estimated or reconstructed.

## 3. No payment, debit or instruction authority

This permission conveys **no** authority to initiate, approve, amend, cancel, recall, release
or reverse any payment, transfer, standing instruction, direct debit or settlement, and no
authority to open, close, restrict or vary any account.

Access credentials issued under this permission must be provisioned against a **read-only**
entitlement profile. If the Bank's channel cannot enforce read-only entitlement technically,
the Bank must state this in writing at section 12 so that KCPL may apply compensating
controls, and no payment-capable credential may be issued under this document.

Any payment authority arises only under a separately executed mandate.

## 4. Authorized persons and systems

Access is granted only to the named individuals and systems recorded below. KCPL must notify
the Bank before any addition, change or removal, and must revoke access within one business
day of a person leaving the relevant role.

| # | Name / system identifier | Role | Channel | Entitlement | Effective | Expiry |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | | | | Read-only | | |
| 2 | | | | Read-only | | |
| 3 | | | | Read-only | | |

Automated system access must be attributable to a named accountable owner. Shared or
generic credentials are not permitted.

## 5. Access channels

The parties will enable only the channels marked below.

| Channel | Enabled | Bank-confirmed detail |
| --- | --- | --- |
| Online/business banking, read-only profile | [ ] | |
| Account-information API (AIS or equivalent) | [ ] | |
| Host-to-host statement feed (MT940 / MT942 / camt.052 / camt.053) | [ ] | |
| SFTP file delivery | [ ] | |
| Secure portal download | [ ] | |

Delivery frequency, cut-off times, time zone and retention period per channel: [complete].

## 6. Technical enrolment required from the Bank

Because this permission is standalone, the connectivity items below must be completed for it
to be operable. Access cannot begin while any applicable row is outstanding.

| Item | Required Bank input | Status |
| --- | --- | --- |
| API base URL and endpoints | Absolute HTTPS URLs for balance, transaction and statement retrieval | |
| OAuth | Client ID, client secret, token URL, scopes, audience, grant type | |
| API gateway | API key or application/channel identifier, where applicable | |
| mTLS | Accepted certificate profile, CSR submission process, signed client certificate, issuing CA chain, SAN rules, revocation and renewal process | |
| IP allowlisting | Confirmation the Bank has allowlisted KCPL's egress addresses at section 7, plus the Bank's own source addresses for any callback | |
| SFTP | Host, port, service username, authentication method, authenticated SHA-256 host-key fingerprint | |
| PGP | Bank public encryption key and fingerprint; registration of KCPL's public signing key | |
| File contract | Directory, naming, schema, encoding, checksum, sequence and rejection format | |
| Credential lifecycle | Expiry notification lead time, rotation procedure, emergency revocation contact | |
| Support | Bank onboarding case reference and named credential owner | |

A client ID and client secret must be distinct values. An identical pair indicates a
placeholder and must be rejected and re-issued.

## 7. KCPL connectivity coordinates

KCPL will confirm its current egress addresses in writing at completion. Addresses are
subject to change on notice, and the parties will agree a change-notification period at
section 12.

| Coordinate | Value | Notes |
| --- | --- | --- |
| Egress addresses for allowlisting | [confirm at completion] | Source addresses the Bank will see |
| Inbound endpoint for Bank callbacks | [confirm at completion] | Ingress only; not a source address |
| Certificate subject to be registered | [confirm at completion] | Provided by CSR |

KCPL will submit a certificate signing request; the private key is generated and retained in
KCPL's key-management system and is never transmitted.

## 8. Data protection, secrecy and permitted use

KCPL may use accessed data only for reconciliation, treasury visibility, custody
administration, audit, regulatory reporting and dispute resolution.

KCPL must not disclose the data except to persons with a legitimate need, the Bank, KCPL's
auditors and regulators, or as required by law. The parties will comply with applicable
banking-secrecy, data-protection and outsourcing requirements, and will record any
cross-border transfer arrangement at section 12.

## 9. Bank records remain authoritative

The Bank's core banking ledger remains the sole authoritative record. Data retrieved under
this permission is a **copy for information**, and:

- Must not be represented as a Bank-issued statement, confirmation or proof of funds unless
  it is the Bank's own signed or certified output.
- Must not be used to create, override or amend a Bank ledger entry.
- Must carry the retrieval timestamp and source channel wherever it is displayed or reported.
- Must be reported as stale where the retrieval is older than the agreed freshness window.

A successful API response, file delivery or portal download evidences **delivery only**, not
the existence, availability or finality of funds.

## 10. Availability, errors and no reliance on inference

The Bank gives no availability warranty for the access channels unless separately agreed.

Where a retrieval fails, returns partial data or cannot be authenticated, KCPL must record
the failure and must not substitute an estimated, cached or derived figure in its place. A
gap must be reported as a gap.

## 11. Audit, logging and review

KCPL will log every access event with the identity used, timestamp, channel, account and data
retrieved, and will retain those logs for [retention period]. The parties will conduct an
access review at least [frequency], and on any change of authorized person, system or channel.

The Bank may audit KCPL's use of the access on reasonable notice.

## 12. Bank statements and conditions

The Bank records here any condition, limitation or disclosure affecting this permission,
including inability to enforce read-only entitlement (section 3), data-residency or
cross-border constraints, change-notification periods, and channel-specific restrictions.

[Bank to complete.]

## 13. Suspension, revocation and termination

Either party may suspend or revoke access immediately on suspected compromise, misuse,
unauthorized disclosure or breach, and will notify the other without undue delay.

On termination, KCPL will cease access, revoke credentials, and confirm in writing the
treatment of retained data in accordance with section 8 and applicable retention law.

## 14. Authorization checklist and signatures

| Required approval/evidence | Status/reference |
| --- | --- |
| Bank product, legal and compliance approval | |
| Account holder consent (if not KCPL) | |
| KCPL board/authorized-signatory approval | |
| Named authorized persons and systems recorded (section 4) | |
| Read-only entitlement confirmed enforceable (section 3) | |
| Technical enrolment complete (section 6) | |
| Connectivity coordinates confirmed and allowlisted (section 7) | |
| Data-protection and secrecy assessment | |
| Access logging and review design approved (section 11) | |
| Named production approvers | |

No access begins while any applicable item is incomplete.

**Bank**

| Field | Value |
| --- | --- |
| Name | |
| Position | |
| Signature | |
| Date | |

**KCPL**

| Field | Value |
| --- | --- |
| Name | |
| Position | |
| Signature | |
| Date | |

**Common account holder** (where not KCPL)

| Field | Value |
| --- | --- |
| Name | |
| Position | |
| Signature | |
| Date | |
