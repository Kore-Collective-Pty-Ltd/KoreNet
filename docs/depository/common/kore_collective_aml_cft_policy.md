# Kore Collective Pty Ltd — AML / CFT Policy

> **DRAFT — FOR COUNSEL REVIEW.** This policy is part of the common pack
> attached to both the Euroclear direct-participation application
> ([`../path_a_direct_participation/01_euroclear_application_pack.md`](../path_a_direct_participation/01_euroclear_application_pack.md)),
> the Clearstream direct-participation application
> ([`../path_a_direct_participation/02_clearstream_application_pack.md`](../path_a_direct_participation/02_clearstream_application_pack.md)),
> and the Investec / BNP Paribas Issuer Agent engagements
> ([`../path_b_issuer_agent/`](../path_b_issuer_agent)).

---

## 1. Purpose and scope

This policy sets out the framework within which Kore Collective Pty Ltd
("**KCPL**") prevents the use of its products, services and infrastructure
for money laundering, terrorist financing, proliferation financing, tax
evasion and sanctions-evasion ("**Financial Crime**"). It applies to every
director, officer, employee, contractor, agent and counterparty of KCPL,
to every product offered by KCPL (including the issuance and administration
of NCDs through the KoreNet NCD portal), and to every business unit and
geography in which KCPL operates.

## 2. Governing regulatory framework

KCPL operates from the Republic of South Africa and is subject to the
following laws and regulations (without limitation):

- The **Financial Intelligence Centre Act, 2001** (Act 38 of 2001) ("**FIC
  Act**"), as amended.
- The **Prevention of Organised Crime Act, 1998** (Act 121 of 1998).
- The **Protection of Constitutional Democracy against Terrorist and
  Related Activities Act, 2004** (Act 33 of 2004).
- The **Financial Sector Regulation Act, 2017** (Act 9 of 2017).
- South African Reserve Bank Prudential Authority directives applicable to
  KCPL where it acts as a financial institution.

Where KCPL holds securities or cash accounts at, or transacts through,
international counterparties (including Euroclear Bank SA/NV, Clearstream
Banking S.A., Investec Bank plc and BNP Paribas Securities Services), KCPL
additionally aligns its policies with the standards of the **Financial
Action Task Force (FATF) 40 Recommendations**, the **EU 6th Anti-Money
Laundering Directive (6AMLD)**, the **UK Money Laundering, Terrorist
Financing and Transfer of Funds (Information on the Payer) Regulations
2017** (as amended) and **US Bank Secrecy Act / USA PATRIOT Act**
expectations for non-US counterparties.

## 3. Governance

| Role | Responsibility |
| --- | --- |
| Board of Directors | Owns the policy. Reviews and re-approves at least annually. |
| Money Laundering Reporting Officer ("**MLRO**") | Day-to-day accountability for AML/CFT compliance. Files Suspicious Transaction Reports ("**STRs**") and Suspicious Activity Reports with the Financial Intelligence Centre. The MLRO has unrestricted access to the Board. |
| Deputy MLRO | Performs the MLRO role in the MLRO's absence; provides four-eyes review of MLRO decisions. |
| Compliance Function | Operationalises this policy: customer due diligence, ongoing monitoring, training, record-keeping, regulator liaison. |
| Internal Audit | Independently tests the effectiveness of the AML/CFT framework at least annually. |
| Every employee | Mandatory annual training; obligation to escalate suspicions to the MLRO without informing the customer (no "tipping off"). |

The Board has nominated [TBD — name] as MLRO and [TBD — name] as Deputy
MLRO; both are accountable individuals registered with the Financial
Intelligence Centre under section 43 of the FIC Act.

## 4. Risk-based approach

KCPL applies a risk-based approach in line with FIC Act Guidance Note 7 and
FATF Recommendation 1. Each customer, product, channel and geography is
scored for inherent Financial Crime risk and rated **Low**, **Medium** or
**High**. Higher-rated relationships are subject to **Enhanced Due
Diligence ("EDD")** and more frequent ongoing review.

Indicative risk drivers:

| Driver | Higher risk |
| --- | --- |
| Customer type | Politically Exposed Person (PEP), shell company, complex multi-jurisdiction structure, non-regulated financial intermediary |
| Geography | FATF-listed jurisdictions, UN/OFAC/EU/HMT sanctions targets, high-corruption indices |
| Product | Bearer instruments, private banking, correspondent banking, payable-through accounts, large-value NCDs without underlying commercial rationale |
| Channel | Non-face-to-face onboarding without robust identity verification, third-party introducers |

## 5. Customer due diligence ("CDD")

For every customer of KCPL, including each holder of an NCD issued through
the KoreNet NCD portal, KCPL performs:

1. **Identification.** Verification of the legal entity (CIPC / equivalent
   foreign register), incorporation documents, address, tax residency.
2. **Beneficial-ownership identification.** Identification of all natural
   persons holding directly or indirectly more than 5% of the customer
   (lower than the FATF 25% threshold by policy), and of the natural
   persons who otherwise exercise control.
3. **Sanctions and PEP screening.** Real-time screening against UN, OFAC,
   EU, HMT, and FIC Act lists. PEP status flagged for EDD.
4. **Source-of-funds / source-of-wealth verification.** For all High-risk
   customers and for all transactions above ZAR 10,000,000 (or
   currency-equivalent), KCPL obtains and documents source-of-funds and
   source-of-wealth.
5. **Purpose and intended nature of the relationship.**
6. **Risk rating.** Recorded in the KoreNet KIP ledger and refreshed on
   every material change (including each new NCD issued to the customer).

CDD is performed *before* the relationship is established (i.e. before the
first NCD is issued or the first cash movement). For NCDs issued through
the KoreNet NCD portal, CDD evidence is referenced by KoreID and persisted
to the ULL (Universal Ledger Layer).

## 6. Enhanced due diligence

EDD is mandatory for: PEPs and their close associates / family members;
customers domiciled in or operating from FATF-listed or sanctions-listed
jurisdictions; correspondent banking relationships; private banking
relationships above ZAR 100,000,000 in aggregate exposure; any customer or
transaction the MLRO designates as High risk.

EDD includes — at a minimum — senior-management sign-off (MLRO + Governor
+ one independent director) before onboarding, in-person identification
where feasible, deeper source-of-funds documentation, lower transaction
thresholds for ongoing-monitoring alerts, and accelerated re-review cycles
(at least every 6 months).

## 7. Sanctions

KCPL operates a **zero-tolerance** sanctions policy. Sanctions screening is
applied to:

- Every customer at onboarding, on every material refresh, and continuously
  thereafter (delta-screen on list updates).
- Every counterparty to every transaction (including originator, beneficiary,
  intermediary banks).
- Every settlement instruction routed via SWIFT, Euroclear EUCLID or
  Clearstream CreationDirect.

The detailed sanctions framework is at
[`./kore_collective_sanctions_screening_policy.md`](./kore_collective_sanctions_screening_policy.md).

## 8. Ongoing monitoring

Every customer relationship is monitored for:

- Transaction patterns inconsistent with the customer's stated purpose,
  source of funds, or risk profile.
- Unusually round-figure transactions, structuring patterns, rapid pass-
  through behaviour, and any pattern resembling typologies published by
  the FATF, the Egmont Group, or the South African Financial Intelligence
  Centre.
- Material changes in beneficial ownership, control, jurisdiction, line of
  business, or sanctions exposure.

Monitoring is performed by the KoreNet Sentinel module (rule-based +
behavioural analytics) with alerts routed to the Compliance team for
disposition within 5 business days, and to the MLRO for STR consideration
within 24 hours of disposition. All dispositions are recorded on the ULL.

## 9. Reporting

The MLRO is solely authorised to file STRs and Terrorism Property Reports
with the Financial Intelligence Centre under sections 29 and 28A of the
FIC Act. No employee may inform a customer that a report has been made or
is being considered.

Cash-threshold reporting (CTR) under section 28 of the FIC Act applies to
all cash transactions at or above ZAR 49,999.99.

## 10. Record keeping

KCPL retains all CDD records, transaction records, screening hits and
their dispositions, STRs, training records and policy review minutes for
at least **five years** from the end of the relationship or the date of
the transaction (whichever is later), in line with section 23 of the FIC
Act, the FATF Recommendation 11, and EU 6AMLD.

Records are stored on the KoreNet KIP ledger (cryptographically anchored
to the ULL) and in encrypted off-line backup.

## 11. Training

Every director, officer and employee receives:

- Induction training within 30 days of appointment.
- Refresher training at least annually.
- Role-specific training for the MLRO, Deputy MLRO, Compliance team and
  any individual with customer-facing or transaction-authorisation
  responsibilities.
- Ad-hoc training following any material regulatory change or material
  internal incident.

Training completion is recorded and reported to the Board annually.

## 12. Independent review

The framework set out in this policy is independently reviewed at least
annually by Internal Audit, and at least every three years by an
independent external firm. Findings and remediation plans are reported to
the Board and to the relevant regulator(s) on request.

## 13. Policy review

This policy is reviewed and re-approved by the Board at least annually,
and ad hoc following any material regulatory or business change.

Approved by the Board of Directors of Kore Collective Pty Ltd on [insert
date].

| Signatory | Capacity | Signature |
| --- | --- | --- |
| Bryan Wayne Maiden | Primary Signatory | _________________________ |
| BW Maiden | Governor | _________________________ |
| Kore Society Sovereign DAO Cooperative | Institutional Authority | _________________________ |
| General Benjii | Chief Operations Officer | _________________________ |
