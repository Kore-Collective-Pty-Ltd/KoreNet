# SAMOS Sponsored Settlement Access — Request to Standard Bank

**Status: DRAFT — prepared 2026-12-28, NOT dispatched. Requires owner review, signature and recipient address.**

Corrected version of `docs/bank-onboarding/sarb-samos-participation-application-za.md`.
Direct SAMOS participation requires a South African banking licence, a valid
SWIFT BIC and full PASA membership (SARB *Starter Pack*, July 2024), so the
sponsored path through a settlement bank is the only available route.

| Dispatch field | Value |
|---|---|
| To | `[REQUIRED — OWNER: Standard Bank H2H relationship contact (Phemelo) email]` |
| Cc | bryan@korecollective.co.za |
| From | bryan@korenet.cloud (owner-authenticated Outlook) |
| Subject | Request for sponsored SAMOS settlement access — Kore Collective Pty Ltd (2020/118214/07) |

Changes from the prepared package (do not reintroduce without evidence):
- Entity status "Sovereign Central Bank / PSP (owner-declared)" replaced with the factual status below.
- BIC `LISAZAJJ` removed — not present in the repo BIC directories; include only with SWIFT registration confirmation.
- FICA status updated from "in preparation" to submitted.

---

Dear Phemelo,

Kore Collective Pty Ltd (registration number 2020/118214/07) requests that
The Standard Bank of South Africa Limited act as its sponsoring settlement
bank for access to the South African Multiple Option Settlement (SAMOS)
system, for the settlement of ZAR payment obligations arising from payments
originated through the KoreNet platform.

**Applicant status:** private company (Pty Ltd); not a registered bank and not
currently licensed or designated by the SARB. FICA accountable-institution
registration has been submitted to the FIC. Applications for PASA/PayInc PCH
participation (EFT credit, RTC, PayShap) were submitted on 22 December 2026,
and an application to the SARB for designation as a clearing system
participant (NPS Act s4(2)(d)(i)) is being lodged in parallel.

**Requested:**
1. Sponsored settlement of our clearing obligations through Standard Bank's SAMOS participation.
2. Authenticated settlement confirmations (settlement reference, participant identifiers, value date).
3. Real-time status, rejection and return/exception flows.
4. Where available under the sponsorship model, queue/liquidity position reporting.
5. A sponsor-support letter for our SARB designation and PASA/PayInc applications, if Standard Bank is willing to sponsor.

**Indicative volumes:** R2.5bn per day (indicative, per owner declaration 2026-12-02).

**Controls:** idempotency key and correlation ID on every instruction; no blind
retry on unknown outcomes; ISO 20022 (pacs.008/pacs.009/pacs.002, camt.052/053/054);
mTLS with HSM/MPC signing; controlled low-value live test before routine use.

Kind regards,

Bryan Wayne Maiden, CEO — Kore Collective Pty Ltd (sole director, CIPC COR14.3)
bryan@korecollective.co.za | bryan@korenet.cloud | +27 73 855 5959

Signed: ______________________  Date: ____________
