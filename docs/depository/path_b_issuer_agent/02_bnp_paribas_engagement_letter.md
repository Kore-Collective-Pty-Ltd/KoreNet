# Engagement Letter — BNP Paribas Securities Services as Issuer Agent / Common Depository / Paying Agent

> **DRAFT — FOR COUNSEL REVIEW.** Parallel engagement to the Investec letter
> ([`./01_investec_engagement_letter.md`](./01_investec_engagement_letter.md)).
> Sent at the same time so KCPL has two competing Issuer Agent quotes and
> redundancy on day one. Differences from the Investec letter are
> highlighted **(BNP-specific)** below.

---

[KCPL LETTERHEAD]

[insert date]

BNP Paribas Securities Services
3 rue d'Antin
75002 Paris
France

with a copy to:

BNP Paribas Securities Services (London Branch)
10 Harewood Avenue
London NW1 6AA
United Kingdom

Attention: **Head of Issuer Services / Global Coverage — Emerging Markets**

Dear Sirs,

## Re: Engagement of BNP Paribas Securities Services as Issuer Agent, Common Depository and Paying Agent for Kore Collective Pty Ltd's NCD Issuance Programme

Kore Collective Pty Ltd ("**KCPL**", **we**, **us**, **our**) — a private
company incorporated in the Republic of South Africa under registration
number 2020/118214/07 — wishes to engage BNP Paribas Securities Services
("**BNP SS**", **you**) to provide the suite of services described below
in respect of our Negotiable Certificate of Deposit ("**NCD**") issuance
programme operated through the KoreNet NCD portal
(`services/ncd-portal`).

## 1. Background

Identical to §1 of [`./01_investec_engagement_letter.md`](./01_investec_engagement_letter.md).
This letter is in respect of Path B (Issuer Agent / Common Depository) and
is sent in parallel to an equivalent engagement letter addressed to
Investec Bank plc. KCPL intends to appoint one or both of BNP SS and
Investec depending on commercial terms, operational profile and KYC
turnaround.

## 2. Services Requested

Identical scope to §2 of the Investec letter:

- **2.1 Issuer Agent** — ISIN, CFI, FISN, LEI allocation and master-data
  maintenance.
- **2.2 Common Depository** — holding of Global Notes / Global
  Certificates on behalf of Euroclear and Clearstream.
- **2.3 Paying Agent** — receipt from KCPL and onward payment of all NCD
  cash flows to Euroclear / Clearstream.
- **2.4 Cash and Settlement Bank** — receipt and disbursement of all NCD
  cash flows via BNP SS nostro accounts at Euroclear / Clearstream.

**(BNP-specific) Additional service we would like BNP SS to consider:**

- **2.5 Triparty Collateral Management** — should KCPL begin a triparty
  repo programme against its NCDs in Year 2, KCPL would prefer to use BNP
  SS's existing triparty platform.

## 3. Operational Interfaces

Identical to §3 of the Investec letter, with the following BNP-specific
points:

- **(BNP-specific)** BNP SS's **NeoLink** portal is the primary
  administrative channel for KCPL operators.
- **(BNP-specific)** BNP SS's **NeoXchange / NeoFile** is the file-based
  channel for batch ISO 20022 instructions.

Sub-account naming convention (identical to Investec):

```
Sub-account: KCPL / <ISSUER_BIC> / <NCD_ID>
Reference:   pof_clearstream_ref = "CDC-<ISIN>" (for Clearstream)
Reference:   pof_euroclear_ref   = "EUC-<ISIN>" (for Euroclear)
```

## 4. KYC and Onboarding

Identical to §4 of the Investec letter. KCPL is willing to share the
common KYC pack ([`../common/`](../common)) with both Investec and BNP SS
simultaneously to keep both onboarding tracks moving in parallel.

## 5. Fees

KCPL requests BNP SS's tariff sheet for the services in §2 and is open to
an annual minimum-volume commitment in exchange for preferential pricing.
KCPL's indicative annual NCD issuance pipeline is
[CONFIDENTIAL — supplied separately under NDA].

## 6. Term and Termination

Identical to §6 of the Investec letter (90 days' written notice; immediate
on uncured material breach; existing NCDs continue to be administered to
maturity).

## 7. Governing Law

KCPL is open to either of the following governing-law options; please
confirm BNP SS's preference:

- **(BNP-specific option A)** **French law**, courts of Paris.
- **(BNP-specific option B)** **English law**, courts of England and Wales
  (aligning with the Investec engagement and the standard ICSD CDA).

## 8. Confidentiality

Identical to §8 of the Investec letter.

## 9. Next Steps

Identical sequence to §9 of the Investec letter (Week 0 board resolution
through Week 6 first-NCD lodgement). KCPL will run the BNP SS and Investec
tracks in parallel; final allocation of NCD volumes between the two will
be decided at Week 5 based on commercial terms.

## 10. Signatories

If the foregoing accurately reflects the basis on which BNP SS is willing
to act, kindly indicate BNP SS's acceptance by signing in the space
provided below and returning a counter-signed copy to KCPL.

Yours faithfully,

For and on behalf of **Kore Collective Pty Ltd**:

| Signatory | Capacity | Signature |
| --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | _________________________ |
| BW Maiden | Governor | _________________________ |
| Kore Society Sovereign DAO Cooperative | Institutional Authority | _________________________ |
| General Benjii | Chief Operations Officer | _________________________ |

Counter-signed for and on behalf of **BNP Paribas Securities Services**:

| Signatory | Capacity | Signature | Date |
| --- | --- | --- | --- |
| _________________________ | _________________________ | _________________________ | _________________________ |
| _________________________ | _________________________ | _________________________ | _________________________ |

---

**Annexes:**
- Annex 1 — Common Depository Agreement (substantially in the form of [`./03_common_depository_agreement_skeleton.md`](./03_common_depository_agreement_skeleton.md))
- Annex 2 — NCD Terms & Conditions for ICSD lodgement ([`./04_ncd_terms_and_conditions_icsd.md`](./04_ncd_terms_and_conditions_icsd.md))
- Annex 3 — KCPL common KYC pack ([`../common/`](../common))
