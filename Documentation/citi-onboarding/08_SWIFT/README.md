# 08 — SWIFT correspondent relationship

Required only if Kore Collective will originate SWIFT messages directly
from its own BIC to Citi N.A. (`CITIUS33`). Not required if all flows go
via CitiConnect API.

## Required artefacts (per `Section F` of the parent checklist)

- Kore Collective BIC assignment confirmation from SWIFT (https://www.swift.com/).
- LEI linkage to the BIC (GLEIF reference).
- SWIFTNet connectivity model (Alliance Lite2 / Service Bureau /
  Alliance Access) and operational status.
- RMA (Relationship Management Application) exchange request to
  `CITIUS33` — reference number and current status.
- RMA Plus authorizations for the specific message types intended:
  PACS.008, PACS.009, MT103, MT202, CAMT.053, CAMT.052.
- SWIFT gpi enrolment confirmation (if applicable) for UETR tracking
  parity with Citi.
- SWIFT test plan with Citi — message exchange via FIN-Copy or a UAT
  BIC pair before going live.

## Owner

Kore Collective — Treasury / SWIFT BIC administrator.

## Do not commit

- Any SWIFT-issued credential (e.g. PKI certificate private key).
- Test FIN messages containing real account numbers, real beneficiary
  names, or real reference numbers. If FIN test transcripts are useful
  to retain, redact account numbers and counterparty names before
  committing.

## May commit

- The Kore Collective BIC itself (a BIC is a public identifier).
- LEI reference (public).
- RMA request reference number (the reference itself is not sensitive).
- A `SWIFT_Test_Plan.md` describing the planned UAT message flow.
