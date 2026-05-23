# Euroclear Bank SA/NV — Direct Participation Application Pack

> **DRAFT — FOR COUNSEL REVIEW.** Do not send. This pack is the applicant's
> internal working draft; the executable application is the form lodged via
> Euroclear's customer onboarding portal, signed by KCPL's authorised
> signatories under the cover of the legal opinion described in
> [`03_belgium_legal_opinion_brief.md`](03_belgium_legal_opinion_brief.md).

---

## A. Applicant

| Field | Value |
| --- | --- |
| Applicant legal name | Kore Collective Pty Ltd ("**KCPL**") |
| Trading name | Kore Collective |
| Form of organisation | Private company limited by shares |
| Place of incorporation | Republic of South Africa |
| Date of incorporation | [TBD — pull from CIPC certificate] |
| Company registration number | 2020/118214/07 |
| Tax identification number (SA) | [TBD — SARS] |
| LEI | [TBD — issue / refresh via GLEIF if expired] |
| Primary BIC | [TBD — to be allocated by SWIFT pre-application] |
| Registered office | [TBD — exact CIPC-registered address] |
| Principal place of business | [TBD] |
| Website | https://korecollective.co.za |

## B. Account / Participation Profile Requested

| Field | Value |
| --- | --- |
| Account type | Direct Participant — Custody & Settlement |
| Securities scope | Debt instruments (NCDs, MTNs, Eurobonds), Eurocommercial Paper, money-market instruments |
| Currencies | EUR, USD, GBP, ZAR, CHF, JPY (initial); MXN once corridor live |
| Settlement modes | DvP (delivery versus payment), FoP (free of payment), Bridge to Clearstream |
| Cash correspondent (EUR) | [TBD — confirm Euroclear-cleared EUR cash correspondent; recommended J.P. Morgan SE / Citibank Europe plc] |
| Cash correspondent (USD) | JPMorgan Chase Bank, N.A. (`CHASUS33`) |
| Cash correspondent (GBP) | [TBD — Investec Bank plc preferred] |
| Connectivity | MyEuroclear (web), EUCLID (SWIFT FIN / FileAct), SWIFT BIC `[TBD]` |
| Estimated annual settlement volume | [CONFIDENTIAL — supplied by KCPL Treasury under NDA] |
| Estimated peak intraday position | [CONFIDENTIAL — supplied by KCPL Treasury under NDA] |

## C. Regulatory Status

KCPL is a private company incorporated in South Africa. Sections to be
completed in the lodged application based on inputs from FSCA / SARB
Prudential Authority counsel:

1. **Primary regulator(s):** [TBD — FSCA registration ref + SARB Prudential
   Authority ref where applicable]
2. **Authorised business activities:** issuance and administration of
   negotiable certificates of deposit, treasury and corporate finance,
   custody arrangements on behalf of affiliated entities.
3. **Capital adequacy:** see
   [`../common/kore_collective_capital_adequacy_statement.md`](../common/kore_collective_capital_adequacy_statement.md).
4. **AML/CFT supervision:** FIC Act (Act 38 of 2001) supervised by the
   Financial Intelligence Centre; group-wide policy at
   [`../common/kore_collective_aml_cft_policy.md`](../common/kore_collective_aml_cft_policy.md).
5. **Sanctions regime:** UN, OFAC, EU and HM Treasury sanctions lists
   screened on every counterparty; policy at
   [`../common/kore_collective_sanctions_screening_policy.md`](../common/kore_collective_sanctions_screening_policy.md).

## D. Beneficial Ownership

Full UBO chain disclosed in
[`../common/kore_collective_ubo_disclosure.md`](../common/kore_collective_ubo_disclosure.md).

## E. Operational Connectivity

| Channel | Status | Notes |
| --- | --- | --- |
| MyEuroclear (web UI) | To be provisioned | Two named primary users + two backup users (see §H) |
| EUCLID over SWIFT FIN | To be provisioned | KCPL BIC `[TBD]` — registered via SWIFT customer onboarding |
| EUCLID over SWIFT FileAct | To be provisioned | For batch settlement instructions and reporting |
| SWIFT InterAct (optional) | To be evaluated | Required only for real-time response messages |
| RNI (Renewable Networking Infrastructure) | Not required initially | Re-evaluate at Year 2 |

KCPL will use the production NCD portal (`services/ncd-portal`) as the
upstream system of record; settlement instructions will be generated as
ISO 20022 messages and routed to EUCLID via SWIFT FIN with KoreNet acting as
the formatter. No direct application-layer connectivity to Euroclear is
required from KoreNet — instructions traverse SWIFT.

## F. Risk and Operational Controls

1. **Four-eyes principle** on every settlement instruction submitted to
   EUCLID — enforced in the NCD portal authorisation flow and mirrored in
   MyEuroclear user roles (maker / checker).
2. **Reconciliation cadence:** end-of-day reconciliation of EUCLID statements
   (MT535 / MT536 / MT537) against the KoreNet internal ledger; breaks
   escalated to the KCPL Operations Desk within one business day.
3. **Business continuity:** primary operations at the KCPL Sandton office;
   secondary site at [TBD]; SWIFT BIC failover via SWIFT Service Bureau
   [TBD — confirm chosen bureau, e.g. Bottomline / Finastra].
4. **Information security:** ISO 27001-aligned controls, mTLS on all internal
   service-to-service traffic (KoreNet "Omega Ultra" posture), Azure Key
   Vault HSM-backed signing for outbound SWIFT messages.
5. **Audit:** external annual audit by [TBD — Big-4 firm]; internal audit
   reviews every six months.

## G. Documents Attached to the Lodged Application

The application will physically attach the following (each individually
notarised and apostilled per the Hague Convention where required):

1. CIPC Certificate of Incorporation of Kore Collective Pty Ltd
2. CIPC Memorandum of Incorporation (MoI), latest amended version
3. Certified copy of the latest CIPC `CoR 14.3` (notice of incorporation)
4. Certified board resolution authorising the application
   (see [`05_board_resolution.md`](05_board_resolution.md))
5. Certified passport copies + proof-of-address for each authorised signatory
6. Audited financial statements for the three most recent financial years
7. AML/CFT policy ([`../common/kore_collective_aml_cft_policy.md`](../common/kore_collective_aml_cft_policy.md))
8. Sanctions policy ([`../common/kore_collective_sanctions_screening_policy.md`](../common/kore_collective_sanctions_screening_policy.md))
9. Capital adequacy statement ([`../common/kore_collective_capital_adequacy_statement.md`](../common/kore_collective_capital_adequacy_statement.md))
10. UBO disclosure ([`../common/kore_collective_ubo_disclosure.md`](../common/kore_collective_ubo_disclosure.md))
11. Belgian-law legal opinion (per [`03_belgium_legal_opinion_brief.md`](03_belgium_legal_opinion_brief.md))
12. Counter-signed bank reference letter from ABSA Bank Limited
13. Counter-signed bank reference letter from JPMorgan Chase Bank, N.A.
14. Tax clearance certificate from SARS

## H. Authorised Users (proposed)

| User | Role at KCPL | MyEuroclear role | SWIFT-side role | Maker / Checker |
| --- | --- | --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | Administrator | Authorised User | Maker + Checker |
| BW Maiden | Governor | Administrator | Authorised User | Checker only |
| General Benjii | COO | Operator | Authorised User | Maker only |
| [TBD — Operations Lead] | Operations | Operator | Authorised User | Maker only |
| [TBD — Compliance Officer] | Compliance | Read-only + Audit | Audit role | Read-only |

## I. Signatories (executing application)

The application is to be signed by all four authorised signatories of KCPL
(per [`../README.md`](../README.md) §"Authorised Signatories"):

| Signatory | Role | Signature |
| --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | _________________________ |
| BW Maiden | Governor | _________________________ |
| Kore Society Sovereign DAO Cooperative | Institutional Authority | _________________________ |
| General Benjii | Chief Operations Officer | _________________________ |

Notarised before a Notary Public of the Republic of South Africa; apostilled
under the Hague Convention; couriered (originals) to:

> Euroclear Bank SA/NV
> 1 Boulevard du Roi Albert II
> 1210 Brussels, Belgium

## J. Fees (illustrative — confirm with Euroclear sales)

| Item | Frequency | Estimated EUR |
| --- | --- | --- |
| Account opening fee | One-off | [Confirm] |
| Annual account-maintenance fee | Yearly | [Confirm — order of magnitude EUR 25k–EUR 60k depending on profile] |
| Per-settlement fee | Per event | [Confirm — Euroclear tariff document] |
| EUCLID connectivity (SWIFT) | Yearly | [Confirm] |
| Cash-account interest charge / credit | As applicable | EONIA / €STR-linked |

## K. Next Steps

1. Book Euroclear pre-application call (KCPL Treasury, week 1).
2. Commission Belgian legal opinion (see [`03_belgium_legal_opinion_brief.md`](03_belgium_legal_opinion_brief.md)).
3. Sign board resolution ([`05_board_resolution.md`](05_board_resolution.md)).
4. Assemble common pack ([`../common/`](../common)).
5. Lodge with Euroclear via MyEuroclear / Euroclear Customer Onboarding (week 8).
