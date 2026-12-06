# SARB FinSurv Authorised Dealer (AD/ADLA) Application — Cross-Border Flows

Submission package enabling the regional/international legs of
`KORE-ZA-SAMOS-ISO20022-DLT-PROD-003` — SADC-RTGS (`sadc-rtgs-v3` adapter),
TCIB where contracted, authorised correspondent banking, and SWIFT — which all
require cross-border payment authority under South African exchange control.

Certification tracking: `config/certification/adapters/sadc-rtgs-v3.certification.json`.

This document is **prepared, not submitted**. Submission is an owner action to
SARB Financial Surveillance (FinSurv), typically supported by a sponsoring
authorised-dealer bank. Fields marked `[REQUIRED — OWNER]` must be completed by
an authorised signatory before dispatch.

---

## Application letter

> **Subject: Application for authorised dealer status (AD/ADLA) — cross-border payment flows — Kore Collective Pty Ltd (reg 2020/118214/07)**
>
> To Financial Surveillance, South African Reserve Bank,
>
> Kore Collective Pty Ltd applies for authority to effect cross-border payments
> as an Authorised Dealer (or Authorised Dealer with Limited Authority, as
> appropriate to our product set) in support of:
>
> - regional settlement via **SADC-RTGS** and TCIB where contracted;
> - **authorised correspondent banking** relationships;
> - **SWIFT / ISO 20022 certified bank connections** for international payments.
>
> We request authority to:
>
> 1. **Process cross-border payments** in and out of South Africa within the
>    limits and categories of the authority granted.
> 2. **Maintain settlement/nostro arrangements** necessary for regional and
>    international legs, through licensed banking counterparties.
> 3. **Report** all cross-border flows per the Balance of Payments reporting
>    requirements and FinSurv directives applicable to the authority granted.
>
> All cross-border instructions carry a unique idempotency key, a UETR where
> applicable, and our `correlationId`. We apply full AML/sanctions screening and
> transaction monitoring before submission and maintain zero-tolerance
> reconciliation of external settlement evidence against internal records.
>
> **Sponsoring authorised-dealer bank (if ADLA):** Standard Bank
> **Flow categories requested:** treasury settlement
> **Currencies/corridors requested:** ZAR/USD, ZAR/EUR, ZAR/CAD, ZAR/GBP, SADC corridors
> **Estimated volumes / values:** R5bn EFT + R2.5bn RTC/SAMOS + R1bn PayShap indicative domestic; cross-border volumes `[REQUIRED — OWNER]`
> **Requested effective window:** ASAP
> **Primary business contact:** Bryan Wayne Maiden, CEO — bryan@korecollective.co.za, +27738555959
> **Compliance officer contact:** Thabiso Morrison Mokoena — `[REQUIRED — OWNER: contact details]`
>
> Signed,
> Bryan Wayne Maiden (ID 7506255091083), CEO — `[date]`
> Counter-signatory: not applicable — sole-director company (CIPC COR14.3)

---

## Annexure A — Entity details

| Field | Value |
|---|---|
| Legal name | Kore Collective Pty Ltd |
| Registration number | 2020/118214/07 |
| Licence status (bank / non-bank) | Sovereign Central Bank / PSP (owner-declared) — AD vs ADLA determination rests with FinSurv |
| Registered address | 169 Trichardts Street, Parkrand, Boksburg, 1459 |
| FICA/RMCP status | Item 12 (money transfers) — registration in preparation |
| FIC accountable-institution registration | `[PENDING — see fic-accountable-institution-registration-za.md]` |
| Sponsoring authorised dealer (if ADLA) | Standard Bank |

## Annexure B — Controls submitted for assessment

| Control | Reference |
|---|---|
| AML/sanctions/PEP screening before release | `paymentReleasePolicy.preSubmissionRequirements` |
| Transaction monitoring | `securityAndCompliance.transactionMonitoringRequired` |
| Zero-unexplained-variance reconciliation | `reconciliation.varianceTolerance` |
| No synthetic posting / no silent rail substitution | `operatingPrinciples`, `routingPolicy` |
| Immutable audit log | `securityAndCompliance.auditLogImmutable` |
| Independent external finality preserved | `finality`, `operatingPrinciples` |
| Unknown outcome → RECONCILING, no blind retry | `paymentReleasePolicy.unknownOutcome` |

## Annexure C — Supporting documents to attach (owner action)

- `[REQUIRED — OWNER]` RMCP / FICA programme document
- `[REQUIRED — OWNER]` Company constitutional documents and director resolutions
- `[REQUIRED — OWNER]` Compliance officer appointment and mandate
- `[REQUIRED — OWNER]` BOP reporting capability statement
- `[REQUIRED — OWNER]` Sponsoring dealer support letter (if ADLA)

## Submission record

| Field | Value |
|---|---|
| Prepared | 2026-11-20 |
| Prepared by | KoreNet engineering (config-level) |
| Submitted to | `[PENDING — SARB FinSurv]` |
| Submitted at | `[PENDING]` |
| Authority reference | `[PENDING]` |
| AD/ADLA licence reference | `[PENDING — enables regional/international legs]` |
