# Clearstream Banking S.A. — Direct Participation Application Pack

> **DRAFT — FOR COUNSEL REVIEW.** Do not send. This pack is the applicant's
> internal working draft; the executable application is the Clearstream
> Customer Setup Form lodged via the Clearstream onboarding portal, signed by
> KCPL's authorised signatories under the cover of the Luxembourg-law legal
> opinion described in
> [`04_luxembourg_legal_opinion_brief.md`](04_luxembourg_legal_opinion_brief.md).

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
| Account type | Direct Customer — International Central Securities Depository |
| Service line | Custody, Settlement, Investment Funds Services (later phase), GSF (later phase) |
| Securities scope | Debt instruments (NCDs, MTNs, Eurobonds), Eurocommercial Paper, money-market instruments |
| Currencies | EUR, USD, GBP, ZAR, CHF, JPY (initial); MXN once corridor live |
| Settlement modes | DvP, FoP, Bridge to Euroclear |
| Cash correspondent (EUR) | [TBD — Clearstream-cleared EUR cash correspondent] |
| Cash correspondent (USD) | JPMorgan Chase Bank, N.A. (`CHASUS33`) |
| Connectivity | CreationOnline (web), CreationDirect (SWIFT FIN + FileAct), Xact File Transfer |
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
| CreationOnline (web UI) | To be provisioned | Two named primary users + two backup users (see §H) |
| CreationDirect (SWIFT FIN) | To be provisioned | KCPL BIC `[TBD]` |
| CreationDirect (SWIFT FileAct) | To be provisioned | For batch settlement instructions and reporting |
| Xact File Transfer | To be evaluated | For ISO 20022 high-volume messaging |
| CASCADE (eligibility only) | Not required initially | T2S liquidity / Eurosystem-eligible securities only |

KCPL will use the production NCD portal (`services/ncd-portal`) as the
upstream system of record; settlement instructions will be generated as
ISO 20022 messages and routed via SWIFT to CreationDirect with KoreNet acting
as the formatter.

## F. Risk and Operational Controls

Identical posture to the Euroclear application — see §F of
[`01_euroclear_application_pack.md`](01_euroclear_application_pack.md).
Differences specific to Clearstream:

- **Bridge to Euroclear:** KCPL will request Bridge enablement at account
  opening so cross-ICSD settlement is possible day one.
- **Vestima link:** out of scope for the initial application.
- **GSF (Global Securities Financing):** out of scope for the initial
  application; revisit at Year 2 if KCPL begins triparty repo activity.

## G. Documents Attached to the Lodged Application

Same document set as the Euroclear application (see §G of
[`01_euroclear_application_pack.md`](01_euroclear_application_pack.md)), with
the Belgian legal opinion replaced by the Luxembourg legal opinion produced
per [`04_luxembourg_legal_opinion_brief.md`](04_luxembourg_legal_opinion_brief.md).

Additional Clearstream-specific attachments:

- Clearstream Customer Profile (CCP) form, fully completed
- Operational profile questionnaire (OPQ)
- Eligibility self-assessment versus CSDR Articles 33 and 36

## H. Authorised Users (proposed)

| User | Role at KCPL | CreationOnline role | SWIFT-side role | Maker / Checker |
| --- | --- | --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | Administrator | Authorised User | Maker + Checker |
| BW Maiden | Governor | Administrator | Authorised User | Checker only |
| General Benjii | COO | Operator | Authorised User | Maker only |
| [TBD — Operations Lead] | Operations | Operator | Authorised User | Maker only |
| [TBD — Compliance Officer] | Compliance | Read-only + Audit | Audit role | Read-only |

## I. Signatories (executing application)

Same four-signatory block as the Euroclear application; notarised before a
Notary Public of the Republic of South Africa, apostilled under the Hague
Convention, couriered (originals) to:

> Clearstream Banking S.A.
> 42 Avenue JF Kennedy
> L-1855 Luxembourg

## J. Fees (illustrative — confirm with Clearstream sales)

| Item | Frequency | Estimated EUR |
| --- | --- | --- |
| Account opening fee | One-off | [Confirm] |
| Annual account-maintenance fee | Yearly | [Confirm] |
| Per-settlement fee | Per event | [Confirm — Clearstream Fee Schedule] |
| CreationDirect connectivity (SWIFT) | Yearly | [Confirm] |
| Bridge to Euroclear add-on | Yearly | [Confirm] |
| Cash-account interest charge / credit | As applicable | €STR-linked |

## K. Next Steps

1. Book Clearstream pre-application call (KCPL Treasury, week 1).
2. Commission Luxembourg legal opinion
   ([`04_luxembourg_legal_opinion_brief.md`](04_luxembourg_legal_opinion_brief.md)).
3. Sign board resolution ([`05_board_resolution.md`](05_board_resolution.md)).
4. Assemble common pack ([`../common/`](../common)).
5. Lodge with Clearstream via CreationOnline / Clearstream Customer
   Onboarding (week 8).
