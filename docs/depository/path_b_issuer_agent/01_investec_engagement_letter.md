# Engagement Letter — Investec Bank plc as Issuer Agent / Common Depository / Paying Agent

> **DRAFT — FOR COUNSEL REVIEW.** This letter is the working draft sent to
> Investec Bank plc to open negotiation; the executable version will be
> placed on Kore Collective Pty Ltd letterhead, signed by the four
> authorised signatories listed in
> [`../README.md`](../README.md), and counter-signed by Investec under its own
> engagement terms.

---

[KCPL LETTERHEAD]

[insert date]

Investec Bank plc
30 Gresham Street
London EC2V 7QP
United Kingdom

Attention: **Head of Issuer Services / Debt Capital Markets**

Cc: Investec Securities (Pty) Ltd, 100 Grayston Drive, Sandown, Sandton 2196, South Africa
Cc: Mphakong Matsomane, Family Office Banker, ABSA Bank Limited

Dear Sirs,

## Re: Engagement of Investec Bank plc as Issuer Agent, Common Depository and Paying Agent for Kore Collective Pty Ltd's NCD Issuance Programme

Kore Collective Pty Ltd ("**KCPL**", **we**, **us**, **our**) — a private
company incorporated in the Republic of South Africa under registration
number 2020/118214/07 — wishes to engage Investec Bank plc ("**Investec**",
**you**) to provide the suite of services described below in respect of our
Negotiable Certificate of Deposit ("**NCD**") issuance programme operated
through the KoreNet NCD portal (`services/ncd-portal`).

## 1. Background

KCPL operates a sovereign-grade financial operating system ("**KoreNet**")
that includes a production NCD issuance pipeline. Each NCD is currently
issued with a placeholder Clearstream / Euroclear registration reference
(BICs `CEDELULLXXX` and `MGTCBEBEECL` respectively). KCPL is pursuing two
parallel paths to obtain real international central securities depository
("**ICSD**") references:

(a) **Path A — Direct Participation.** Direct application by KCPL to
    Euroclear Bank SA/NV and Clearstream Banking S.A., expected to take
    three to six months per ICSD.

(b) **Path B — Issuer Agent / Common Depository (this engagement).**
    Lodgement of NCDs through Investec's existing direct participations at
    Euroclear and Clearstream, which we estimate can be live within
    four to eight weeks of clear KYC.

This letter is in respect of Path B. We are pursuing Path A in parallel.

## 2. Services Requested

We request that Investec provide each of the following services:

### 2.1 Issuer Agent

Issuer Agent services in respect of each NCD issued by KCPL under the
programme, including:

- Allocation of an **ISIN** (and, where appropriate, a **CFI**, **FISN** and
  **LEI** reference) for each NCD, via the relevant National Numbering
  Agency (Investec's preferred agency being the South African STRATE NNA
  or the ANNA service);
- Notification to Euroclear and Clearstream of each new ISIN and the
  delivery of the relevant Common Code(s);
- Updating the ISIN and security master records on each material event in
  the life of the NCD (issuance, rollover, partial repayment, maturity,
  default).

### 2.2 Common Depository

Common Depository services in respect of each NCD issued under the
programme as a Global Note, including:

- Holding the Global Note (or, where dematerialised, the Global
  Certificate) on behalf of Euroclear and Clearstream as Common Depository
  in accordance with the standard ICSD Common Depository Agreement
  (the **"CDA"**), substantially in the form attached as Annex 1.
- Maintaining the position records reconciling the Global Note balance
  against Euroclear's and Clearstream's books.
- Effecting authentications, exchanges, marking, and cancellations of the
  Global Note as instructed by KCPL or under the terms of the NCD.

### 2.3 Paying Agent

Paying Agent services in respect of each NCD issued under the programme,
including:

- Receipt from KCPL of all amounts payable on each NCD (interest, principal
  and any other amounts).
- Onward payment of those amounts to Euroclear's and Clearstream's cash
  accounts on the relevant due date in the relevant currency (initial
  currencies: EUR, USD, GBP, ZAR, CHF, JPY; MXN once corridor live).
- Maintenance of the Paying Agent records.

### 2.4 Cash and Settlement Bank

Receipt and disbursement of all cash flows associated with each NCD,
including the proceeds of issuance, periodic interest payments, redemption
proceeds and any default-related amounts, via Investec's nostro accounts
at Euroclear and Clearstream.

## 3. Operational Interfaces

KCPL will instruct Investec via:

- **SWIFT FIN** messaging (ISO 20022 `pacs.008`, `pacs.009`, `sese.023`,
  `sese.024` and related), routed through KCPL's BIC (to be allocated by
  SWIFT pre-application) or, in the interim, through ABSA Bank Limited
  (`ABSAZAJJ`).
- **Investec Online Banking** and/or **Investec Connect API** for
  administrative instructions.
- **KoreNet NCD portal** (`services/ncd-portal`) as the upstream system of
  record. The portal already supports `pof_clearstream_ref`,
  `pof_euroclear_ref`, `pof_custody_ref`, `beneficiary_swift_bic` and
  related fields per `services/ncd-portal/app.py`.

Investec will reflect each NCD against Investec's omnibus accounts at
Euroclear and Clearstream under a dedicated sub-account naming convention
to be agreed:

```
Sub-account: KCPL / <ISSUER_BIC> / <NCD_ID>
Reference:   pof_clearstream_ref = "CDC-<ISIN>" (for Clearstream)
Reference:   pof_euroclear_ref   = "EUC-<ISIN>" (for Euroclear)
```

## 4. KYC and Onboarding

KCPL acknowledges that Investec will be required to perform its own KYC
on KCPL and its UBOs before this engagement can become operative. KCPL
will provide, at no charge to Investec, the documentation set summarised
in [`../README.md`](../README.md) §"Authorised Signatories" and
[`../common/`](../common):

- Board resolution authorising this engagement
  ([`../path_a_direct_participation/05_board_resolution.md`](../path_a_direct_participation/05_board_resolution.md)
  resolves "ICSD applications" but is drafted broadly enough to cover this
  engagement; a separate resolution will be passed if Investec requires
  one in different form).
- AML/CFT policy
  ([`../common/kore_collective_aml_cft_policy.md`](../common/kore_collective_aml_cft_policy.md)).
- Sanctions screening policy
  ([`../common/kore_collective_sanctions_screening_policy.md`](../common/kore_collective_sanctions_screening_policy.md)).
- Capital adequacy statement
  ([`../common/kore_collective_capital_adequacy_statement.md`](../common/kore_collective_capital_adequacy_statement.md)).
- UBO disclosure
  ([`../common/kore_collective_ubo_disclosure.md`](../common/kore_collective_ubo_disclosure.md)).
- Audited financial statements for the three most recent financial years.
- Certified passport / proof-of-address for each of the four authorised
  signatories.
- Tax clearance certificate from SARS.

## 5. Fees

KCPL requests Investec's tariff sheet for the services in §2 and is
prepared to discuss an annual minimum-volume commitment in exchange for
preferential pricing. KCPL's indicative annual NCD issuance pipeline is
[CONFIDENTIAL — supplied separately under NDA] across the listed
currencies.

KCPL will additionally settle all reasonable third-party fees passed
through by Investec (Euroclear and Clearstream fees, NNA fees, SWIFT
fees, courier fees for any physical Global Notes).

## 6. Term and Termination

This engagement is proposed to commence on the date both parties have
signed and Investec has cleared KCPL's KYC, and is to continue until
terminated by either party on **90 days' written notice**, or with
immediate effect on a material breach not remedied within 30 days of
notice. Any NCD already issued and lodged at the date of termination
shall continue to be administered under this engagement until it has
matured or been redeemed.

## 7. Governing Law

This engagement is proposed to be governed by **English law** and the
parties submit non-exclusively to the **courts of England and Wales**.

## 8. Confidentiality

Each party will treat the other party's confidential information
(including this letter and all schedules) as strictly confidential and
will use it only for the purposes contemplated by this engagement.

## 9. Next Steps

We propose the following sequence:

| Step | Owner | Target |
| --- | --- | --- |
| KCPL board resolution dated | KCPL Governance | Week 0 |
| This engagement letter executed | KCPL + Investec | Week 1 |
| KCPL KYC pack delivered to Investec | KCPL Compliance | Week 1 |
| Investec KYC clearance | Investec | Week 4 |
| Common Depository Agreement signed | KCPL + Investec | Week 5 |
| Sub-account naming convention agreed | KCPL Operations + Investec Issuer Services | Week 5 |
| First ISIN allocated, first live NCD lodged | Investec Issuer Services | Week 6 |

## 10. Signatories

If the foregoing accurately reflects the basis on which Investec is
willing to act, kindly indicate Investec's acceptance by signing in the
space provided below and returning a counter-signed copy to KCPL.

Yours faithfully,

For and on behalf of **Kore Collective Pty Ltd**:

| Signatory | Capacity | Signature |
| --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | _________________________ |
| BW Maiden | Governor | _________________________ |
| Kore Society Sovereign DAO Cooperative | Institutional Authority | _________________________ |
| General Benjii | Chief Operations Officer | _________________________ |

Counter-signed for and on behalf of **Investec Bank plc**:

| Signatory | Capacity | Signature | Date |
| --- | --- | --- | --- |
| _________________________ | _________________________ | _________________________ | _________________________ |
| _________________________ | _________________________ | _________________________ | _________________________ |

---

**Annexes:**
- Annex 1 — Common Depository Agreement (substantially in the form of [`./03_common_depository_agreement_skeleton.md`](./03_common_depository_agreement_skeleton.md))
- Annex 2 — NCD Terms & Conditions for ICSD lodgement ([`./04_ncd_terms_and_conditions_icsd.md`](./04_ncd_terms_and_conditions_icsd.md))
- Annex 3 — KCPL common KYC pack ([`../common/`](../common))
