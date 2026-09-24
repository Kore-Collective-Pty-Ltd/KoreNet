<!-- KoreNation · Kore Collective (Pty) Ltd -->

# KORENATION — Oman Fund-Release Pack

**23 September 2026**

**Prepared by:** Kore Collective (Pty) Ltd, registration 2020/118214/07 ("KCPL")
**Platform:** KoreNation
**Reference:** KRN-OM-MOF-20260923-001
**Operating mode:** OMEGA_FULL · OmegaFinal
**Status:** Request pack. No funds committed, confirmed, released or instructed.

## Contents

| # | Document | Purpose |
|---|---|---|
| 00 | [00_LETTER_TO_MINISTER_OF_FINANCE_OMAN_20260923.md](00_LETTER_TO_MINISTER_OF_FINANCE_OMAN_20260923.md) | Covering letter to H.E. the Minister of Finance, incl. the requested amounts |
| 01 | [01_REQUIREMENTS_SCHEDULE_20260923.md](01_REQUIREMENTS_SCHEDULE_20260923.md) | What is required from the Ministry, the Central Bank and Sohar; evidence standard; critical path; blockers register |
| 02 | [02_DRAFT_FORMS_AND_CAPTURE_FIELDS_20260923.md](02_DRAFT_FORMS_AND_CAPTURE_FIELDS_20260923.md) | Forms F-1 to F-10 — KYC, UBO/PEP, source of funds & origin of wealth, beneficiary capture, bank confirmation, ACK |
| 03 | [03_TECHNICAL_AND_ONBOARDING_ANNEX_20260923.md](03_TECHNICAL_AND_ONBOARDING_ANNEX_20260923.md) | Online onboarding, connectivity, ACK taxonomy, contract schedule, permissions register |
| 04 | [04_PROCESS_FLOW_DIAGRAMS_20260923.md](04_PROCESS_FLOW_DIAGRAMS_20260923.md) | Flow diagrams — release sequence, Gate 0, source of funds, ACK classes, direction of travel |
| 05 | [05_RELEASE_PROCESS_INFOGRAPHIC_20260923.svg](05_RELEASE_PROCESS_INFOGRAPHIC_20260923.svg) | One-page branded visual of the release sequence |
| 06 | [06_LOCATION_AND_PROVENANCE_STATEMENT_20260923.md](06_LOCATION_AND_PROVENANCE_STATEMENT_20260923.md) | Answers "where are the vaults and funds?" - where each record lives, and what it is not |

## Amounts requested

| Ref | Requested | Form | Note |
|---|---|---|---|
| T-1 | USD **250,000,000 — 500,000,000** | Bank wire | Approval envelope sought at the **USD 500m** upper bound; tranching acceptable |
| T-2 | **not less than USD 20,000,000** equivalent | Digital asset | Flagged by us as the leg **most likely to be refused**; folds back into T-1 if so |

These are **amounts requested**, not amounts held. Every figure is expressly subject to
the Gate 0 answer at Annex 02, Form F-6.

## Coverage check

| Requirement | Where |
|---|---|
| Letter to the Minister of Finance | Annex 00 |
| What we need from Oman / Central Bank / Sohar | Annex 01 §3–§5 |
| Draft documents with capture fields | Annex 02, Forms F-1 to F-10 |
| Basic KYC | Annex 02, Forms F-1, F-2, F-3 |
| Source of funds **and** origin of wealth | Annex 02, Form F-4 Parts A–F |
| Permissions needed | Annex 01 §5; Annex 03 §6 (obtain / grant / internal) |
| Acknowledgement (ACK) | Annex 02, Form F-9 (receipt) and F-10 (settlement) |
| ACK taxonomy — why an early ACK is not money | Annex 03 §4; Annex 04 §4 |
| Business account opening | Annex 01 §3.3; Annex 02 F-1; Annex 03 §2 |
| Online onboarding | Annex 03 §2 |
| Technical information | Annex 03 §3 |
| Contracts to be signed | Annex 01 §8; Annex 03 §5 |
| Infographic | Annex 05 |
| Flow diagrams | Annex 04 |
| "Where are the vaults and the funds?" | Annex 06 |

## Evidence position — read before sending

This pack is written as a **request**. It deliberately does not assert that funds are
held in Oman to KCPL's order, because nothing in this repository evidences that. The
measured position on 23 September 2026:

| Question | Measured answer | Source |
|---|---|---|
| Is there a bank-issued statement, MT940, or account confirmation from an Omani bank? | **No.** No Omani statement or advice exists in this repository or in the settlement statement tables. | `settlement.inward_statement_entries`; repo memory `inward-statement-store-exists-but-unfed.md` |
| What is the "Sohar vault"? | An internal record `oman_sohar_islamic_banking`, OMR 12,000,000,000, `source: "PayLockX Integration Institutional"`. It carries no account number, no IBAN, no custodian and no beneficial-owner field. | `config/portal/comprehensive_vault_proof_of_reserves.json` L345 |
| Does a vault record evidence bank funds? | **No.** A vault row is an internal ledger assertion. Attribution runs one way only: bank-confirmed money may be attributed to a vault; a vault row can never become money in a bank account. | `SAMPLE_BANK_PERMISSION_VAULT_COMMON_ACCOUNT_SUBLEDGER_20260826.md` §3, §4, §8 |
| What is the "Oman grant"? | A **conditional proposal** pack dated 2026-08-13 with `fundsCommitted: false`, `fundsDisbursed: false`, `credentialsIssued: false`, `bankInstructionCreated: false`. Direction of the proposed USD 50bn is KCPL → Oman, not Oman → KCPL. | `deliverables/country_grant_proposals/2026-08-13/countries/oman/manifest.json` |
| Is Sohar International Bank a real counterparty? | **Yes.** SOHAR INTERNATIONAL BANK S.A.O.G, BIC `BSHROMRU`, Muscat, Oman — present in the ISO 9362 BIC directory. | `bic_directory_raw.json` L15891 |
| Is there an onboarded relationship with Sohar? | **No.** The correspondent record shows `kycStatus: PENDING`, `amlStatus: PENDING`, `sanctionsScreening: PENDING`. | `config/accounts/correspondents/middle_east-1.json` |
| Is there a working payment rail to Oman? | **No.** `bank_profiles.py` registers three banks only — CEKOSKBX, FIRNZAJJ, SBZAZAJJ. `BSHROMRU` is not among them. | `korenet_infrastructure/banking_rails/bank_profiles.py` |

### What this means for the timeline

Funds cannot move tonight. A first-time cross-border corporate relationship with an
Omani bank requires, at minimum: corporate account opening and CDD at Sohar, Central
Bank of Oman clearance for an outward transfer of this size, and a signed payment
mandate. None of these exist. The honest critical path is in document 01, §7.

### Direction of the grant — confirm before sending

The 2026-08-13 pack proposes a grant **from** KCPL **to** Oman. The request in this
pack is for a release **to** KCPL. These are opposite directions. Confirm which is
intended before the letter is issued; the letter carries a bracketed field for this.
