# Card association evidence requests — 2026-12-08

Requests for the registration records needed by the card program activation checklist in
[kore-cards-kcm1-kcm2-crm-publication-checklist.v1.json](../../../config/releases/kore-cards-kcm1-kcm2-crm-publication-checklist.v1.json)
(`BIN_IIN_SPONSOR_OR_ASSIGNMENT_VERIFIED`, `CARD_NETWORK_ATTESTATION_OR_CERTIFICATION_VERIFIED`,
`KORENET_CONTRACTUAL_PROGRAM_ROLE_VERIFIED`, `PROGRAM_ID_VERIFIED`, `LEGAL_ISSUER_IDENTIFIED`).

Background: go-live determination `RCPT-KCARD-GOLIVE-20261206-7c1e2a40` found no association-issued
registration document for any network (see `Receipts/health/20261206-kore-card-ecosystem-golive-determination.json`).

## Before sending

1. Fill the placeholders in each letter: dispatch date, signatory, contact details and response channel.
2. Send through the channel each network already uses with the Kore Association, where one exists.
3. Record the dispatch date below.

## Tracking

| Recipient | Reference | Status | Sent | Response received |
|---|---|---|---|---|
| [Registration Authority for ISO/IEC 7812 (Issuer Identification Numbers)](./01_kore_association_iin_registration_authority.md) | `KORE-ASSOC-EVID-ISO7812-20261208` | Not sent | — | — |
| [Visa](./02_visa.md) | `KORE-ASSOC-EVID-VISA-20261208` | Not sent | — | — |
| [Mastercard](./03_mastercard.md) | `KORE-ASSOC-EVID-MC-20261208` | Not sent | — | — |
| [American Express](./04_american_express.md) | `KORE-ASSOC-EVID-AMEX-20261208` | Not sent | — | — |
| [UnionPay International](./05_unionpay_international.md) | `KORE-ASSOC-EVID-UPI-20261208` | Not sent | — | — |
| [Discover Global Network / Diners Club International](./06_discover_diners.md) | `KORE-ASSOC-EVID-DGN-20261208` | Not sent | — | — |
| [JCB International](./07_jcb.md) | `KORE-ASSOC-EVID-JCB-20261208` | Not sent | — | — |

## When documents arrive

Do not edit or regenerate them. Submit the originals through
`RB-CARD-EXTERNAL-EVIDENCE-INTAKE-001` (ACTIVE, evidence-only), which hashes, archives and verifies
each item and marks the matching gate checks VERIFIED or DEFICIENT.

Documents produced inside KoreNet, including the output of `issue_card_issuing_licenses.py`, are
not association evidence and will be rejected by the intake.
