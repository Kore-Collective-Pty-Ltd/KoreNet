# KoreNation Sovereign Grant — Uganda: Contract & Onboarding Set

**Status: CONDITIONAL PROPOSAL — NO FUNDS COMMITTED OR DISBURSED.**
No credentials, treasury account, vault, UETR, SWIFT message, ledger entry, or
proof-of-funds artifact exists for this engagement. Nothing in this set may be
executed, activated, or represented as approved funding.

This set is the contract and onboarding paperwork referenced (but not
generated) by the existing conditional proposal pack for Uganda:

| Field | Value |
|---|---|
| Existing proposal pack | `deliverables/country_grant_proposals/2026-08-13/countries/uganda/` |
| Pack manifest | `deliverables/country_grant_proposals/2026-08-13/countries/uganda/manifest.json` |
| Registry source | `korenet_infrastructure/sovereign/global_nations_registry.py` |
| Registry SHA-256 (as of pack) | `8fdbba0e4e62cf2efbfbb0eed12bb20d0162ad9efa70875df0f77d12d32c986e` |
| Indicative grant (registry value, unconfirmed FX) | USD 50,000,000,000.00 ≈ UGX 189,000,000,000,000.00 at configured rate 3,780.00 UGX/USD |
| Country | Uganda (UG / UGA), Africa, capital Kampala |
| Central bank | Bank of Uganda |

The proposal pack's own "Details requiring bilateral completion" section
states that programme owners, beneficiaries, procurement routes, disbursement
milestones, authorized bank accounts, governing law, and dispute resolution
are "intentionally left for verified bilateral agreement." The three
documents below are that paperwork — drafted, unexecuted, and requiring
counsel review and counterparty completion before anything is signed.

## Contents

1. [`00_Sovereign_Grant_Agreement_DRAFT.md`](./00_Sovereign_Grant_Agreement_DRAFT.md)
   — the contract. A DRAFT skeleton (bracketed placeholders throughout) for
   counsel review. Not binding until Conditions Precedent are satisfied and
   an actual dated, signed original exists.
2. [`01_Country_Onboarding_Application_Form.md`](./01_Country_Onboarding_Application_Form.md)
   — the Uganda instance of the generic
   [`docs/forms/country-onboarding-form.md`](../../forms/country-onboarding-form.md)
   template, pre-filled only with the values already verified in the
   registry (legal name, capital, central bank, currency). Every field that
   requires a real government representative to supply — contacts, domains,
   signatories, DNS token — is left blank for them to complete.
3. [`02_Authorized_Signatory_and_Banking_Details_Form.md`](./02_Authorized_Signatory_and_Banking_Details_Form.md)
   — the banking/KYC onboarding form needed to satisfy the "verified banking
   arrangements" and "authorized bank accounts" conditions precedent called
   out in the proposal pack's governance document. No account numbers are
   invented; the form only supplies the fields to be completed.

## What this set does **not** do

- It does not commit, reserve, transfer, or make available any funds.
- It does not create a vault, treasury account, credential, or bank
  instruction.
- It cannot be executed, approved, or countersigned by an AI agent. Every
  signature block is blank and must be completed by a human officer with
  actual authority to bind their party.
- It does not confirm the FX rate. The registry FX rate (3,780.00 UGX/USD) is
  reproduced unchanged from configuration and must be replaced with a dated,
  sourced market rate before any financial decision, per the proposal pack's
  own instruction.
- Governing law, dispute-resolution forum, and disbursement banking details
  are left as placeholders — this repository has no verified source for
  those facts and they must not be invented.

## Sequence to execution (informational only — not a runbook)

1. Nominate authorized government, central-bank, legal, and compliance
   representatives (per the proposal pack's "Requested next step").
2. Counterparty completes and returns the Country Onboarding Application
   Form (`01_...md`) and the Banking Details Form (`02_...md`).
3. KoreNet governance and Uganda's authorized representatives complete the
   due-diligence workstreams listed in the proposal pack's Governance
   document (authority/beneficial-ownership verification, sanctions/PEP
   screening, AML/CFT, anti-bribery, procurement integrity, data
   protection, banking validation, independent legal review).
4. Counsel finalizes the bracketed terms in the Grant Agreement
   (`00_...md`) — governing law, disbursement schedule, programme scope —
   and both parties execute.
5. Only after execution, completed onboarding, and passing due diligence
   does any operational activation proceed — and only through a registered
   runbook with an exact human confirmation phrase, PNR preflight, and
   kill-switch clearance, per KoreNet's standing governance
   (`AGENTS.md`).
