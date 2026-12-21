# Anti-Fraud Policy

| Field | Value |
|---|---|
| **Title** | Anti-Fraud Policy |
| **Document ID** | AFRA-30-ANTI-FRAUD-POLICY |
| **Version** | 1.0.0 |
| **Status** | DRAFT — pending Owner approval |
| **Purpose** | Prevent, detect and respond to fraud against the programme and its beneficiaries. |
| **Scope** | All personnel, contractors, partners and grant recipients. |
| **Owner** | Finance Director |
| **Assurance** | Board, Audit Committee |
| **Generated** | 2026-09-08 |

---

## 1. POSITION

**Zero tolerance.** Fraud is reported to the authorities. It is not settled
privately, and it is not resolved by quiet departure.

No concern may be concealed for reputational reasons. Suspicion is not a finding
of fraud; qualified investigators and counsel assess the facts and legal duties.
The reporting requirement is programme policy, not a universal criminal-law conclusion.

---

## 2. WHERE THE RISK ACTUALLY SITS

For the proposed intermediary-delivery model, assess the following risk scenarios.
They are not verified incidents, current operations or measured risk rankings.

| Risk | Mechanism | Control |
|---|---|---|
| **Ghost beneficiaries** | Payment for people who do not exist | Independent verification of a sample |
| **Diversion** | Funds reach the partner, not the beneficiary | Beneficiary-level confirmation |
| Inflated costs | Overstated invoices | Benchmarking, competitive process |
| Duplicate claims | Same activity funded twice | Cross-programme reconciliation |
| Procurement fraud | Collusion, kickbacks | Segregation, rotation |
| Payroll fraud | Non-existent staff | Reconciliation to contracts |
| Data manipulation | Altered results to trigger payment | Source-data verification |

**The first two require beneficiary-level delivery assurance.** A processed payment
alone does not establish that intended beneficiaries received assistance.

### 2.1 Why verification must be independent

A partner reporting its own delivery is reporting on itself. Verification that
relies solely on the partner's records cannot by itself provide independent assurance.

Independent verification of a sample is a programme minimum, alongside the other
controls below. Its scope and resources require a documented risk assessment.

---

## 3. THE DATA CONSTRAINT

Detecting ghost beneficiaries requires beneficiary-level data — the most sensitive
data the programme touches, and the most dangerous if it leaks.

| Requirement | Tension |
|---|---|
| Enough data to verify existence | Minimum data for protection |
| Retention for audit | Deletion for privacy |
| Sharing for verification | Confidentiality |

There is no clean resolution. The position taken: **verify a sample, not the
population**; verify in place without extracting identifiers where possible; and
never build a central beneficiary register when a sample answers the question.

See [DATA_PROTECTION_POLICY.md](DATA_PROTECTION_POLICY.md).

---

## 4. PREVENTIVE CONTROLS

| Control | Requirement |
|---|---|
| Segregation of duties | Requester ≠ approver ≠ payer ≠ reconciler |
| Maker-checker | Every payment, no exception for urgency |
| Bank detail changes | Verified by call-back to a **known** number, never one in the request |
| Payment to contracted party only | Named account, matching jurisdiction |
| Competitive procurement | Above threshold |
| Delegated authority | Written, with limits |
| Reconciliation | Monthly, by someone not processing payments |
| Partner due diligence | Before funds flow |

### 4.1 The bank-detail control

Invoice-redirection fraud — an email purporting to change bank details — is the
a scenario this control addresses. A routine-looking or urgent request still
requires independent verification; it is not itself proof of fraud.

**The call-back must use a number already held, never one supplied in the
request.** Urgency in a payment-detail change is itself the red flag.

---

## 5. DETECTION

| Method | Frequency |
|---|---|
| Independent verification of a beneficiary sample | Per disbursement cycle |
| Bank reconciliation | Monthly |
| Exception reporting — round sums, duplicates, weekend entries | Continuous review signals, not findings of fraud without investigation |
| Supplier and staff bank-detail matching | Quarterly |
| Internal audit | Annual |
| Whistleblowing channel | Continuous |

The whistleblowing channel is a required fraud control. Verify its operation;
no comparative detection-rate claim is supported here.

---

## 6. RESPONSE

| # | Step |
|---|---|
| 1 | Preserve evidence; suspend routine deletion |
| 2 | Secure evidence before any authorised interview; do not presume guilt or evidence destruction |
| 3 | Notify Finance Director and Board |
| 4 | Authorised humans assess lawful protective suspension and holds on related payments; preserve maker-checker, fair process and audit; no automated execution authority is created |
| 5 | Independent investigation |
| 6 | Report to competent authorities under programme policy and applicable duties; counsel verifies lawful timing, content and handling without suppressing required reporting |
| 7 | Notify donors where their funds are affected |
| 8 | Pursue recovery |
| 9 | Record; fix the control that failed |

### 6.1 Step 7

Do not conceal material findings from affected donors. Verify contractual and
legal notification duties and protect personal information and investigations.

---

## 7. WHAT WOULD BREACH THIS POLICY

1. Settling a fraud privately.
2. Not reporting to the authorities.
3. Not informing an affected donor.
4. A payment without maker-checker.
5. A bank-detail change without independent call-back.
6. Verification relying solely on partner records.
7. Confronting a suspect before evidence is secured.
8. Failing to fix the control that failed.

---

## DEPENDENCIES

| Dependency | Status |
|---|---|
| Finance Director | No verified appointment supplied here |
| Board and Audit Committee | No verified constitution or oversight arrangements supplied here |
| Whistleblowing channel | No verified operating channel supplied here |
| Independent verification capability | No verified capability, partner or budget records supplied here |
| Banking and payment systems | No verified entity, account or operational evidence supplied here; absence is not established |

## REFERENCES

1. [ANTI_BRIBERY_POLICY.md](ANTI_BRIBERY_POLICY.md)
2. [WHISTLEBLOWING_POLICY.md](WHISTLEBLOWING_POLICY.md)
3. [DATA_PROTECTION_POLICY.md](DATA_PROTECTION_POLICY.md)
4. [../31_Legal/DISPUTE_MANAGEMENT.md](../31_Legal/DISPUTE_MANAGEMENT.md)
5. [Charter of Assumptions](../00_Programme_Governance/CHARTER_OF_ASSUMPTIONS.md) Articles 2.5, 3 and 8.

Source scope: internal risk scenarios and proposed controls only, not incident
findings, measured fraud prevalence or legal advice. Counsel and independent
investigators must verify facts and cite applicable law before legal conclusions.
Financial human approvals, segregation and audit remain mandatory.

## APPROVALS

| Role | Name | Status | Date |
|---|---|---|---|
| Programme Owner | Bryan Wayne Maiden | PENDING | — |
| Finance Director | — | No verified appointment or approval supplied here | — |
| Board | — | No verified constitution or approval supplied here | — |

## REVISION HISTORY

| Version | Date | Author | Change |
|---|---|---|---|
| 1.0.0 | 2026-09-08 | Benjii Prime | Initial policy |

## CROSS REFERENCES

| Target | Relationship |
|---|---|
| [WHISTLEBLOWING_POLICY.md](WHISTLEBLOWING_POLICY.md) | Primary detection route |
| [ANTI_BRIBERY_POLICY.md](ANTI_BRIBERY_POLICY.md) | Adjacent controls |
| [../31_Legal/CONTRACT_STANDARD.md](../31_Legal/CONTRACT_STANDARD.md) | Audit right, term 7 |
