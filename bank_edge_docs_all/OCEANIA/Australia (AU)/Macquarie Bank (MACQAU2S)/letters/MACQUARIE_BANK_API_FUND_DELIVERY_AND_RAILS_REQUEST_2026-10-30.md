# Macquarie Bank — API Fund Delivery and Payment Rails Request

**Prepared:** 30 October 2026
**Applicant:** Kore Collective Pty Ltd (reg 2020/118214/07)
**Counterparty:** Macquarie Bank Limited
**Owner of this document:** Kore Collective Treasury / Operations

**Purpose:** We are being issued an API key by Macquarie Bank. Before we configure
anything on our side, we need written confirmation of (a) everything else required
for that key to actually **deliver funds**, and (b) the **payment rails** the API
channel can reach — including whether Macquarie offers a single "universal" payment
initiation surface or per-rail products.

This document requests information. It does not authorize a payment, settlement,
credential change, or production activation. Possession of an API key is not, by
itself, treated by KoreNet as authority or capability to move funds.

---

## The request

> **Subject: API key enablement — fund delivery requirements and payment rails — Kore Collective Pty Ltd (reg 2020/118214/07)**
>
> Dear Macquarie Bank API / Transaction Banking team,
>
> We are completing technical onboarding for our Macquarie banking relationship. An
> API key is being issued to Kore Collective Pty Ltd, and before we build against it
> we need the following confirmed in writing.
>
> ### Part 1 — What is required for the API key to deliver funds
>
> We understand the key alone does not initiate or settle payments. Please confirm
> each of the following for the accounts to be exposed:
>
> 1. **Product entitlements.** Which payment products must be switched on per account
>    (payments initiation, bulk/batch payments, international/FX payments, account
>    reporting), and whether API access requires a separate enrolment beyond our
>    online banking mandate.
> 2. **Account mandate.** Which accounts the key may debit and credit, in which
>    currencies; authorised signatories; and whether API-submitted instructions
>    execute immediately or queue for dual/multi-authorisation in online banking.
> 3. **Limits.** Per-transaction, per-day, and per-rail limits; how limit increases
>    are requested; and whether API limits differ from portal limits.
> 4. **Payee requirements.** Whether beneficiaries must be pre-registered or
>    "trusted" before an API payment can be made to them, and any payee-verification
>    step (BSB/account validation, Confirmation of Payee, PayID resolution).
> 5. **Identity and security beyond the key.** Whether the API key is sufficient on
>    its own, or must be combined with OAuth2 client credentials (client ID +
>    secret), an mTLS client certificate, IP allowlisting, or request signing —
>    and the issuance process for each. Please state, per product, the complete
>    credential set required to authenticate.
> 5a. **Product mapping and execution authority.** Please confirm which Macquarie
>    product the key is issued under — e.g. DEFT API, Macquarie Connect, Direct
>    Uploads, or another API channel — and whether API-submitted payment
>    instructions execute end-to-end, or still require a human release step in
>    Macquarie Business Online (as Direct Uploads does). We need to know which
>    product, if any, delivers funds fully by API.
> 6. **Sandbox / UAT.** A test environment, test data, and the certification steps
>    Macquarie requires before production promotion.
> 7. **Ambiguity rules.** Idempotency-key / duplicate-submission semantics, the exact
>    meaning of each payment status, and the correct handling of an ambiguous
>    outcome (e.g. timeout after submission). We will not automatically resubmit a
>    payment after an ambiguous timeout.
> 8. **Status and evidence.** How payment receipt, acceptance, posting, rejection,
>    return, and reversal are reported (API status endpoints, webhooks, or file
>    advices), including the bank reference fields we must store as evidence.
> 9. **Cut-offs and value dating.** Submission windows, cut-off times, value-date
>    rules, and holiday calendars per payment type.
> 10. **Fees.** The fee schedule per payment type and rail, including FX margins on
>     cross-border instructions.
>
> ### Part 2 — Payment rails
>
> Separately from the key itself, please confirm which of the following rails are
> reachable via the API channel, and which require a different channel
> (portal, host-to-host file, or SWIFT):
>
> | Rail | Required? | Reachable via API? | Notes for Macquarie to complete |
> |---|---|---|---|
> | NPP / Osko (incl. PayID addressing, single credit transfer) | Yes | | |
> | BECS / direct entry (bulk credit files or API-initiated) | Yes | | |
> | RTGS / RITS (high-value AUD, same-day) | Yes | | |
> | SWIFT cross-border (MT103 / ISO 20022 pacs.008, gpi UETR tracking) | Yes | | Which currencies and correspondents? |
> | BPAY | Preferred | | |
> | PayTo / direct debit (inbound collection) | Preferred | | |
> | Universal / smart-routed payment initiation (one endpoint, bank routes to the appropriate rail) | Please confirm existence | | If offered, please provide its product name and spec |
>
> For every rail confirmed: please supply the message/file format and version
> (ISO 20022 pain.001/pacs.008, native format, or other), the maximum message size
> or records per batch, and the settlement timeframe the instruction receives.
>
> ### Part 3 — Commercial and contact points
>
> Please also confirm:
>
> 1. The nominated business owner, technical onboarding owner, security contact,
>    operations contact, and incident escalation contact on Macquarie's side.
> 2. The product schedule or contract governing API payment initiation, and the
>    onboarding ticket/reference for this request.
> 3. The approved secure channel for credential and certificate exchange. We will
>    not send or receive secrets, private keys, or certificate material over
>    ordinary email, and we keep UAT and production credentials strictly separate.
>
> We will not configure an endpoint, entitlement, or rail that has not been
> confirmed by Macquarie in writing, and we will not infer capability from a key
> that merely authenticates.
>
> Kind regards,
>
> **Bryan Maiden**
> Kore Collective Pty Ltd — Treasury / Operations

---

## Fields to capture from the reply

| Field | Value | Confirmed by |
|---|---|---|
| API key alone sufficient (yes/no) | | |
| OAuth2 client credentials required | | |
| mTLS client certificate required | | |
| IP allowlisting required | | |
| Products entitled per account | | |
| Mandate / dual-authorisation model | | |
| Per-transaction / daily limits | | |
| Payee pre-registration required | | |
| Sandbox base URL | | |
| Production base URL | | |
| Idempotency / duplicate rules | | |
| Status webhook or polling endpoint | | |
| NPP/Osko via API | | |
| BECS via API | | |
| RTGS/RITS via API | | |
| SWIFT via API | | |
| BPAY | | |
| PayTo / direct debit | | |
| Universal payment endpoint offered | | |
| Message formats + versions per rail | | |
| Fee schedule reference | | |
| Business / technical / security / ops contacts | | |
| Onboarding ticket reference | | |
