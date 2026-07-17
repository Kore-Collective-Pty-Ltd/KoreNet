# Common Depository Agreement — Skeleton

> **DRAFT — FOR COUNSEL REVIEW.** Skeleton of the standard ICSD Common
> Depository Agreement ("**CDA**") to be entered into between Kore
> Collective Pty Ltd as Issuer and the appointed Common Depository
> (Investec Bank plc and/or BNP Paribas Securities Services). The CDA is
> substantially based on the standard form published by the ICMSA
> (International Capital Market Services Association) but adapted for the
> KoreNet NCD programme.

---

## THIS COMMON DEPOSITORY AGREEMENT

is made on [insert date]

**BETWEEN:**

1. **Kore Collective Pty Ltd**, a private company incorporated in the
   Republic of South Africa under registration number 2020/118214/07,
   having its registered office at [TBD] (the **"Issuer"**); and
2. **[Investec Bank plc / BNP Paribas Securities Services]**, a [bank
   incorporated under the laws of England and Wales / a société en
   commandite par actions incorporated under the laws of France], having
   its registered office at [insert address] (the **"Common Depository"**).

**WHEREAS:**

(A) The Issuer operates a Negotiable Certificate of Deposit issuance
    programme administered through the KoreNet NCD portal (the
    **"Programme"**).

(B) Each Negotiable Certificate of Deposit issued under the Programme that
    is to be settled through the international central securities
    depositories Euroclear Bank SA/NV ("**Euroclear**") and Clearstream
    Banking S.A. ("**Clearstream**", and together with Euroclear, the
    "**ICSDs**") will be represented by a Global Note (or, where
    dematerialised, a Global Certificate) deposited with the Common
    Depository.

(C) The Common Depository has agreed to hold the Global Notes / Global
    Certificates on behalf of the ICSDs and to perform the related
    services described in this Agreement.

**NOW IT IS AGREED:**

### 1. Definitions and Interpretation

In this Agreement (unless the context otherwise requires):

- **"Authorised Officer"** of a party means an officer authorised in
  writing to act on behalf of that party for the purposes of this
  Agreement;
- **"Business Day"** means a day on which TARGET2 is open and, in respect
  of any payment in a currency other than euro, on which banks are open
  in the principal financial centre of that currency;
- **"CDA"** means this Common Depository Agreement;
- **"CDC"** means a unique reference allocated by Clearstream to each
  Global Note / Global Certificate;
- **"Common Code"** means the seven-digit common code allocated by the
  ICSDs to each Global Note / Global Certificate;
- **"EUC"** means a unique reference allocated by Euroclear to each Global
  Note / Global Certificate;
- **"Final Maturity Date"** has the meaning given in the Terms and
  Conditions of the relevant NCD;
- **"Global Note"** means a global certificate representing one or more
  NCDs deposited with the Common Depository under this Agreement;
- **"ICSDs"** has the meaning given in Recital B;
- **"Issuance Notice"** means a notice substantially in the form set out
  in Schedule 1, by which the Issuer notifies the Common Depository of a
  new issuance under the Programme;
- **"NCD"** means a Negotiable Certificate of Deposit issued under the
  Programme;
- **"Programme"** has the meaning given in Recital A;
- **"Terms and Conditions"** means, in respect of any NCD, the terms and
  conditions of that NCD substantially in the form of
  [`./04_ncd_terms_and_conditions_icsd.md`](./04_ncd_terms_and_conditions_icsd.md).

### 2. Appointment

The Issuer hereby appoints the Common Depository as common depository for
each Global Note / Global Certificate issued under the Programme on the
terms and subject to the conditions of this Agreement. The Common
Depository accepts the appointment.

### 3. Deposit of Global Notes

3.1 The Issuer shall deliver to the Common Depository, in respect of each
    issuance under the Programme, a single Global Note duly authenticated
    by an Authorised Officer of the Issuer, together with an Issuance
    Notice in the form set out in Schedule 1.

3.2 On receipt of a Global Note and the related Issuance Notice, the
    Common Depository shall:

    (a) verify, on a four-eyes basis, that the Global Note is in
        registered or bearer form (as applicable) and that it is duly
        authenticated;
    (b) hold the Global Note on behalf of the ICSDs in accordance with
        this Agreement;
    (c) confirm the Common Code, CDC and EUC allocations to the Issuer
        and to the ICSDs by SWIFT message; and
    (d) update the Issuer's records to reflect the Global Note as lodged
        (which will be reflected in the KoreNet NCD portal under the
        instrument's `pof_clearstream_ref` and `pof_euroclear_ref`
        fields).

### 4. Settlement and Custody

4.1 The Common Depository shall reflect each Global Note as held on its
    books in a segregated sub-account in the name of the Issuer under
    the naming convention:

    ```
    KCPL / <ISSUER_BIC> / <NCD_ID>
    ```

4.2 The Common Depository shall not commingle the Global Notes with its
    own assets or with the assets of any other client.

4.3 Settlements in the Global Notes between participants of the ICSDs
    shall be effected book-entry within the ICSDs against the Common
    Depository's omnibus position.

### 5. Payments

5.1 The Issuer shall fund the Common Depository's payment account, in
    the relevant currency, with the amount due on each NCD by no later
    than 11:00 (London time) on the Business Day immediately preceding
    the relevant payment date.

5.2 The Common Depository shall, on receipt of the funds, pay them
    onward to the cash accounts of Euroclear and Clearstream pro rata
    to their holdings of the relevant NCD, in good and immediately
    available funds in the relevant currency, by no later than 11:00
    (London time) on the relevant payment date.

5.3 Funding failure: if the Issuer fails to fund the payment account by
    the cut-off in clause 5.1, the Common Depository shall not be
    obliged to advance its own funds. The Common Depository shall
    immediately notify the Issuer, both ICSDs, and KoreNet Sentinel
    (the Issuer's operational monitoring agent) by SWIFT and by email.

### 6. Marking, Exchange, and Cancellation

6.1 Increases / decreases in the principal amount of any Global Note are
    to be marked on the Global Note by the Common Depository on the
    instruction of the Issuer's Authorised Officer.

6.2 At Final Maturity, the Common Depository shall cancel the Global
    Note, return it to the Issuer marked "Cancelled — Paid in Full" and
    update the Common Code records with the ICSDs.

### 7. KYC and AML/CFT

The Issuer warrants that it has performed and will continue to perform
appropriate AML/CFT and sanctions diligence on every party for whom an
NCD is issued under the Programme, in line with the policy at
[`../common/kore_collective_aml_cft_policy.md`](../common/kore_collective_aml_cft_policy.md).
The Common Depository's own AML/CFT obligations remain with the Common
Depository as a matter of the regulations applicable to it.

### 8. Information Sharing

8.1 The Issuer authorises the Common Depository to share with each ICSD
    such information about the Global Notes and the underlying NCDs as
    that ICSD reasonably requires for the operation of the Programme.

8.2 The Common Depository authorises the Issuer to share information
    about the Programme with each ICSD, with KoreNet operational
    systems, and with the Issuer's external auditors.

### 9. Representations and Warranties

Each party represents and warrants to the other on the date of this
Agreement and on each Issuance Date that it is duly organised, has the
power and authority to enter into and perform this Agreement, has
obtained all necessary authorisations, and is not in breach of any law
or contract by entering into this Agreement.

### 10. Indemnity

Each party shall indemnify the other against any loss, cost or expense
suffered by the other as a direct result of the indemnifying party's
fraud, wilful default, or negligence in the performance of this
Agreement. Indirect, consequential and punitive losses are excluded
(other than in cases of fraud).

### 11. Fees

11.1 The Common Depository's fees are set out in Schedule 2. They are
     invoiced monthly in arrears and payable within 30 days of receipt
     of an undisputed invoice.

11.2 The Issuer additionally reimburses the Common Depository's
     reasonable out-of-pocket expenses (ICSD fees, NNA fees, SWIFT
     fees, courier fees) on a pass-through basis.

### 12. Term and Termination

12.1 This Agreement is effective from the date written above and
     continues until terminated under clause 12.2.

12.2 Either party may terminate this Agreement on **90 days' written
     notice**, or with immediate effect on a material breach not
     remedied within 30 days of notice.

12.3 On termination, the Common Depository shall continue to perform
     its duties in respect of any Global Note lodged before the
     termination date until that Global Note matures or has been
     redeemed in full.

### 13. Confidentiality

Each party agrees to treat the other party's confidential information
as strictly confidential and to use it only for the purposes
contemplated by this Agreement.

### 14. Governing Law and Jurisdiction

14.1 This Agreement is governed by **English law** [or, if BNP SS so
     elects, French law per
     [`./02_bnp_paribas_engagement_letter.md`](./02_bnp_paribas_engagement_letter.md) §7].

14.2 The parties submit to the **non-exclusive jurisdiction of the
     courts of England and Wales** [or Paris, as elected].

### 15. Schedules

- **Schedule 1 — Form of Issuance Notice**

  > To: [Common Depository], cc: Euroclear, Clearstream
  > From: Kore Collective Pty Ltd
  > Date: [issuance date]
  >
  > Issuance Notice — NCD <NCD_ID> | ISIN <ISIN> | Common Code <code>
  >
  > | Field | Value |
  > | --- | --- |
  > | Issuer | Kore Collective Pty Ltd (reg. 2020/118214/07) |
  > | NCD ID | <NCD_ID> from KoreNet NCD portal |
  > | ISIN | <ISIN> |
  > | Common Code | <Common Code> |
  > | Series / Tranche | <Series> / <Tranche> |
  > | Currency | <CCY> (initial: EUR, USD, GBP, ZAR, CHF, JPY; MXN once corridor live) |
  > | Principal | <Principal> |
  > | Issue Date | <Issue Date> |
  > | Maturity Date | <Final Maturity> |
  > | Coupon | <Rate> p.a., <Day Count> |
  > | Form | Bearer / Registered, Global Note Yes / No |
  > | Beneficiary Holder | <Holder Name> |
  > | Beneficiary Bank | <Bank Name> |
  > | Beneficiary SWIFT/BIC | <SWIFT/BIC> |
  > | Beneficiary Branch | <Branch> |
  > | Beneficiary Account | <Account No> |
  > | UETR | <UETR> (canonical UUIDv4 lowercase hyphenated, 36 chars) |
  > | KoreID | <KoreID> |
  > | Custody Account Holder | KCPL via Common Depository omnibus |
  > | Custody Sub-Account | KCPL / <ISSUER_BIC> / <NCD_ID> |
  > | Custody Reference | <pof_custody_ref> |
  > | Authorised by | <four authorised signatories> |

- **Schedule 2 — Fees** (to be agreed; tariff sheet to be attached on
  finalisation).

- **Schedule 3 — Authorised Officers of the Issuer** (specimen
  signatures to be attached).

- **Schedule 4 — Authorised Officers of the Common Depository**
  (specimen signatures to be attached).

---

## SIGNATURES

For and on behalf of **Kore Collective Pty Ltd**:

| Signatory | Capacity | Signature |
| --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | _________________________ |
| BW Maiden | Governor | _________________________ |
| Kore Society Sovereign DAO Cooperative | Institutional Authority | _________________________ |
| General Benjii | Chief Operations Officer | _________________________ |

For and on behalf of **[Investec Bank plc / BNP Paribas Securities Services]**:

| Signatory | Capacity | Signature |
| --- | --- | --- |
| _________________________ | _________________________ | _________________________ |
| _________________________ | _________________________ | _________________________ |
