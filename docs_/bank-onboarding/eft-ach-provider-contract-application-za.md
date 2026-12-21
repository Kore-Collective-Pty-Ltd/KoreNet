# EFT/ACH Provider Contract Application — South Africa

Submission package for the `CONTRACTED_PROVIDER` requirement of
`KORE-ZA-SAMOS-ISO20022-DLT-PROD-003` (`eft-credit-za-v3` adapter).

Certification tracking: `config/certification/adapters/eft-credit-za-v3.certification.json`.

This document is **prepared, not submitted**. KoreNet cannot send it — submission is
an owner action to the provider (BankservAfrica direct participation or a sponsoring
bank's EFT service). Fields marked `[REQUIRED — OWNER]` must be completed by an
authorised signatory before dispatch.

---

## Application letter

> **Subject: Application for EFT credit submission service — Kore Collective Pty Ltd (reg 2020/118214/07)**
>
> To the EFT Services / Sponsoring Bank Onboarding team,
>
> Kore Collective Pty Ltd applies for contracted access to the EFT credit rail for
> South African ZAR payments originating from our settlement platform (KoreNet).
>
> We are applying for:
>
> 1. **EFT credit submission** — batch file and/or API submission of ZAR credit
>    instructions, per your published production file or API profile.
> 2. **Authenticated submission receipts** — a signed/authenticated acknowledgement
>    per submission carrying a provider-assigned submission reference.
> 3. **Status and return flows** — delivery of processed/rejected status records and
>    PASA return/reversal reason codes (R01–R99 or your documented equivalent) to our
>    designated channel.
> 4. **Settlement evidence** — authenticated credit evidence and statement feeds
>    (camt.053 or your documented equivalent) for reconciliation.
>
> We do not request write access to any customer bank ledger outside the contracted
> EFT service. All submissions will carry a unique idempotency key and our
> `correlationId`; we operate a strict no-blind-retry policy and reconcile unknown
> outcomes with you before resubmission.
>
> **Estimated volumes and values:** R5bn (indicative, per owner declaration 2026-12-02)
> **Requested go-live window:** ASAP
> **Primary business contact:** Bryan Wayne Maiden, CEO — bryan@korecollective.co.za, +27738555959
> **Technical contact:** Bryan Wayne Maiden — bryan@korenet.cloud, +27738555959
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
| Country of incorporation | South Africa |
| Registered address | 169 Trichardts Street, Parkrand, Boksburg, 1459 |
| VAT number | N/A |
| Income tax reference | 9043142281 |
| FICA/RMCP status | Item 12 (money transfers) — registration in preparation |
| PASA/participant identifiers (if held) | BIC: LISAZAJJ |
| Sponsoring bank (if indirect) | Standard Bank — or direct participation where eligible |

## Annexure B — Technical profile requested

| Item | Requested |
|---|---|
| Submission channel | Production file drop (SFTP) **or** certified API profile — provider to specify |
| Message profile | pain.001 credit transfer initiation; pacs.002 status; pacs.004 returns; camt.029 resolution; camt.052/053/054 reporting |
| Batch processing | Yes — per rail schedule and cutoffs |
| Return/reversal handling | Full PASA reason-code delivery required |
| Duplicate protection | Idempotency key + provider duplicate detection |
| Authentication | mTLS + provider-issued credentials; secrets held in managed vault, never in files |

## Annexure C — Compliance confirmations sought

- Provider confirms submission receipts are authenticated (signed or mutually
  authenticated channel).
- Provider confirms return/reversal reason codes are delivered in the agreed format.
- Provider confirms settlement evidence format suitable for zero-variance
  reconciliation (amount, currency, beneficiary account, value date, provider
  reference).
- Provider states certification/test cycle requirements for production acceptance.

## Submission record

| Field | Value |
|---|---|
| Prepared | 2026-11-19 |
| Prepared by | KoreNet engineering (config-level) |
| Submitted to | `[PENDING — Standard Bank onboarding, via H2H relationship channel (Phemelo) — owner action]` |
| Submitted at | `[PENDING]` |
| Provider reference | `[PENDING]` |
| Executed contract reference | `[PENDING — closes CONTRACTED_PROVIDER requirement]` |
