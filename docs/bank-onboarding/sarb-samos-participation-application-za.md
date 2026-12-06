# SARB SAMOS Participation / Sponsored-Path Application — South Africa

Submission package for the `AUTHORIZED_PARTICIPANT_OR_SPONSORED_PATH` requirement of
`KORE-ZA-SAMOS-ISO20022-DLT-PROD-003` (`samos-rtgs-za-v3` adapter), feeding gate
`GATE-SAMOS-OR-SPONSORED-PATH`.

Certification tracking: `config/certification/adapters/samos-rtgs-za-v3.certification.json`.

This document is **prepared, not submitted**. Submission is an owner action to SARB
(National Payment System Department) or to the sponsoring settlement bank. Fields
marked `[REQUIRED — OWNER]` must be completed by an authorised signatory before
dispatch.

---

## Application letter

> **Subject: Application for SAMOS participation / sponsored settlement access — Kore Collective Pty Ltd (reg 2020/118214/07)**
>
> To the National Payment System Department / Sponsoring Settlement Bank,
>
> Kore Collective Pty Ltd applies for authorised access to the South African
> Multiple Option Settlement (SAMOS) system for the settlement of high-value,
> time-critical ZAR payments, either as:
>
> - **(a) a direct SAMOS participant**, or
> - **(b) a sponsored participant** under an agreement with a licensed settlement
>   bank — **Standard Bank of South Africa Ltd** (sponsored path selected per
>   owner decision 2026-12-05).
>
> We are applying for:
>
> 1. **Settlement instructions** — submission of ZAR settlement instructions in
>    central bank money, per the SAMOS ISO 20022 message profile.
> 2. **Authenticated settlement evidence** — delivery of final settlement
>    confirmations carrying the SAMOS settlement reference, participant
>    identifiers, and value date, over a mutually authenticated channel.
> 3. **Status and exception flows** — real-time settlement status, rejection
>    notifications, and return/exception handling per the SAMOS operating rules.
> 4. **Liquidity and queue visibility** — where applicable to the participation
>    model, read access to queue/liquidity position reporting.
>
> We do not request authority to write to any ledger other than through the
> authorised SAMOS settlement path. All instructions carry a unique idempotency
> key and our `correlationId`; we operate a strict no-blind-retry policy and
> reconcile unknown settlement outcomes before any resubmission.
>
> **Settlement account (if direct participation):** not applicable — sponsored path; settlement through the sponsor bank's SAMOS participation
> **Sponsoring bank (if sponsored path):** Standard Bank — or direct participation where eligible
> **Estimated daily volumes / values:** R2.5bn (indicative, per owner declaration 2026-12-02)
> **Requested admission window:** ASAP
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
| Entity type / licence status | Sovereign Central Bank / PSP (owner-declared) — direct vs sponsored eligibility to be confirmed by SARB |
| Registered address | 169 Trichardts Street, Parkrand, Boksburg, 1459 |
| FICA/RMCP status | Item 12 (money transfers) — registration in preparation |
| BIC / participant identifiers (if held) | BIC: LISAZAJJ |
| Sponsoring settlement bank (if indirect) | Standard Bank — or direct participation where eligible |

## Annexure B — Technical profile requested

| Item | Requested |
|---|---|
| Connectivity | SARB-specified production connectivity (SWIFT/ISO 20022 gateway or provider network) |
| Message profile | SAMOS ISO 20022 profile — pain.001/pacs.008/pacs.009 submission, pacs.002 status, camt.052/053/054 reporting, return/exception messages |
| Mutual authentication | mTLS / provider-issued credentials; signing via HSM or MPC |
| Participant identifiers | To be issued/confirmed by SARB or sponsor |
| Settlement evidence feed | Authenticated final-settlement confirmations with participant match |
| Failure handling | Return/exception flows exercised in test before production |

## Annexure C — Certification prerequisites acknowledged

- Production connectivity verified against SARB/sponsor endpoints.
- Message profile certified against the SAMOS implementation profile.
- Mutual authentication and participant identifiers verified.
- Settlement evidence feed verified end-to-end in controlled test.
- Return/exception flow tested.
- Controlled low-value live settlement test executed under
  `GATE-CONTROLLED-LIVE-TRANSACTION` before routine use.

## Submission record

| Field | Value |
|---|---|
| Prepared | 2026-11-20 |
| Prepared by | KoreNet engineering (config-level) |
| Submitted to | `[PENDING — Standard Bank onboarding (sponsored path), via H2H relationship channel (Phemelo) — owner action]` |
| Submitted at | `[PENDING]` |
| Authority reference | `[PENDING]` |
| Participation/sponsor agreement reference | `[PENDING — closes AUTHORIZED_PARTICIPANT_OR_SPONSORED_PATH]` |
