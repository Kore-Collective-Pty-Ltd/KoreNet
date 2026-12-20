# RTC Provider Contract Application — South Africa

Submission package for the `CONTRACTED_PROVIDER` requirement of
`KORE-ZA-SAMOS-ISO20022-DLT-PROD-003` (`rtc-za-v3` adapter).

Certification tracking: `config/certification/adapters/rtc-za-v3.certification.json`.

This document is **prepared, not submitted**. Submission is an owner action to the
RTC service provider or sponsoring bank. Fields marked `[REQUIRED — OWNER]` must
be completed by an authorised signatory before dispatch.

---

## Application letter

> **Subject: Application for Real-Time Clearing service access — Kore Collective Pty Ltd (reg 2020/118214/07)**
>
> To the RTC Services / Sponsoring Bank Onboarding team,
>
> Kore Collective Pty Ltd applies for contracted access to the Real-Time
> Clearing rail for ZAR payments originating from our settlement platform
> (KoreNet), either through your direct service or a sponsoring participant
> bank.
>
> We are applying for:
>
> 1. **RTC credit submission** — initiation of ZAR real-time payments per your
>    production certification profile.
> 2. **Authenticated status** — real-time accept/reject status over a mutually
>    authenticated channel; UI-portal status alone is not acceptable to our
>    release policy.
> 3. **Rejection and return handling** — structured rejection/return reason
>    codes per the RTC/PASA profile.
> 4. **Settlement reconciliation** — authenticated settlement records or
>    statement feeds sufficient for zero-unexplained-variance reconciliation.
>
> All submissions carry a unique idempotency key and our `correlationId`; we
> operate a strict no-blind-retry policy and reconcile unknown outcomes with you
> before resubmission.
>
> **Sponsoring participant bank (if indirect):** Standard Bank — or direct participation where eligible
> **Estimated volumes / values:** R2.5bn (indicative, per owner declaration 2026-12-02)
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
| Registered address | 169 Trichardts Street, Parkrand, Boksburg, 1459 |
| FICA/RMCP status | Item 12 (money transfers) — registration in preparation |
| Sponsoring participant bank (if indirect) | Standard Bank — or direct participation where eligible |

## Annexure B — Technical profile requested

| Item | Requested |
|---|---|
| Submission channel | Provider API or bank host-to-host — provider to specify |
| Message profile | ISO 20022 pacs.008 submission, pacs.002 status, provider-documented return handling |
| Authentication | mTLS + provider-issued credentials; managed secrets only |
| Duplicate protection | Idempotency key honoured + provider-side dedup |

## Annexure C — Compliance confirmations sought

- Provider confirms statuses are authenticated.
- Provider confirms settlement/statement evidence format for zero-variance reconciliation.
- Provider states production certification and test-cycle requirements.

## Submission record

| Field | Value |
|---|---|
| Prepared | 2026-11-20 |
| Prepared by | KoreNet engineering (config-level) |
| Submitted to | `[PENDING — Standard Bank onboarding, via H2H relationship channel (Phemelo) — owner action]` |
| Submitted at | `[PENDING]` |
| Provider reference | `[PENDING]` |
| Executed contract reference | `[PENDING — closes CONTRACTED_PROVIDER]` |
