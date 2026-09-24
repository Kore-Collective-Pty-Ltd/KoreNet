# KoreNet Evidence Pack Template

**Classification:** Confidential — Regulatory Use  
**Purpose:** Structured evidence template for SARB SAMOS RTGS domestic transactions and SWIFT cross-border transactions. Complete one pack per transaction. All fields marked **[REQUIRED]** must be populated before the transaction is considered evidenced. Fields marked **[CONDITIONAL]** apply only to the indicated rail.

---

## Section 0: Transaction Summary

| Field | Value |
|---|---|
| Transaction Reference | `[REQUIRED]` Internal KoreNet correlationId (UUID v4) |
| Amount | `[REQUIRED]` Numeric value to 2 decimal places |
| Currency | `[REQUIRED]` ISO 4217 3-letter code (e.g., ZAR, USD, EUR) |
| Value Date | `[REQUIRED]` YYYY-MM-DD |
| Settlement Rail | `[REQUIRED]` ONE of: `SAMOS_RTGS` / `SWIFT_MT103` / `SWIFT_MX_PACS008` |
| Originator Account | `[REQUIRED]` Account identifier (masked if required for data classification) |
| Beneficiary Account | `[REQUIRED]` Account identifier |
| Status | `[REQUIRED]` `SETTLED` / `PENDING` / `REVERSED` / `COMPLIANCE_HOLD` |
| Pack Prepared By | `[REQUIRED]` Name and employee ID of preparer |
| Pack Prepared At | `[REQUIRED]` ISO 8601 timestamp with SAST offset (+02:00) |

> **Note:** The `Settlement Rail` field in this summary must match the rail field in the KoreNet event payload. Any discrepancy between this pack and the KoreNet audit log is a compliance finding requiring escalation to the CCO.

---

## Section 1: Rail Confirmation

### 1A — SAMOS RTGS Rail [CONDITIONAL: SAMOS_RTGS only]

| Field | Value |
|---|---|
| SAMOS Queue ID | `[REQUIRED]` Assigned by originating bank's RTGS interface at message submission |
| SARB Settlement Reference | `[REQUIRED]` Official SAMOS transaction number issued by SARB upon settlement acceptance |
| Settlement Batch ID | `[REQUIRED]` SARB clearing batch identifier |
| Clearing Cycle Stamp | `[REQUIRED]` SARB clearing cycle date/time (SAST) |
| Settlement Finality Confirmed | `[REQUIRED]` YES — SARB-issued confirmation of irrevocable settlement |
| UETR | `[REQUIRED: ABSENT]` — UETR must NOT be present for SAMOS_RTGS. If populated, this transaction has a rail-separation violation. |

### 1B — SWIFT Rail [CONDITIONAL: SWIFT_MT103 or SWIFT_MX_PACS008]

| Field | Value |
|---|---|
| UETR | `[REQUIRED]` UUID v4 — 36-char hyphenated hex `xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx` |
| SWIFT Message Type | `[REQUIRED]` MT103 or pacs.008 |
| FIN Copy ACK Reference | `[REQUIRED]` SWIFT ACK/NAK reference or equivalent confirmation artefact |
| GPI Tracker Status | `[REQUIRED]` ACCC (Accepted and Completed Credit) or equivalent ISO 20022 terminal status |
| GPI Confirmation Timestamp | `[REQUIRED]` ISO 8601 |
| Receiving BIC | `[REQUIRED]` BIC of the receiving financial institution |
| Correspondent BIC | `[CONDITIONAL]` BIC of intermediary/correspondent bank if applicable |
| Nostro/Vostro Account Ref | `[CONDITIONAL]` Nostro or vostro account reference if correspondent route used |
| Charges Code | `[REQUIRED]` OUR / SHA / BEN |
| MX Message ID | `[CONDITIONAL: pacs.008 only]` ISO 20022 message identifier |

---

## Section 2: Debit Evidence (Originating Bank)

| Field | Value |
|---|---|
| Bank Name | `[REQUIRED]` Full legal name of originating bank |
| Core Banking Reference | `[REQUIRED]` Internal core banking debit entry reference |
| Debit Ledger Timestamp | `[REQUIRED]` ISO 8601 timestamp (SAST) from core banking system |
| Debit Amount Confirmed | `[REQUIRED]` Must equal transaction amount in Section 0 |
| Debit Currency Confirmed | `[REQUIRED]` Must equal currency in Section 0 |
| Internal Deal Reference | `[REQUIRED: SAMOS_RTGS]` Originating bank's internal deal or instruction reference |
| Authorising Officer 1 | `[REQUIRED]` Name, title, and employee ID |
| Authorising Officer 2 | `[REQUIRED]` Name, title, and employee ID (must differ from Officer 1 — 4-eyes) |
| Dual-Auth Timestamp | `[REQUIRED]` ISO 8601 — must precede value date |
| Treasury Mandate Reference | `[REQUIRED]` Reference to treasury mandate authorising this transaction limit |
| Document System Reference | `[REQUIRED]` Link or reference to debit evidence document in document management system |

> **Prohibited:** Blockchain hash, proprietary ledger entry, AI-generated confirmation, or any artefact not originating from the bank's regulated core banking system may not serve as primary debit evidence.

---

## Section 3: Credit Evidence (Beneficiary Bank)

| Field | Value |
|---|---|
| Bank Name | `[REQUIRED]` Full legal name of receiving/beneficiary bank |
| Core Banking Credit Reference | `[REQUIRED]` Internal core banking credit entry reference at beneficiary bank |
| Credit Ledger Timestamp | `[REQUIRED]` ISO 8601 timestamp (SAST or local timezone with offset) from beneficiary bank's core system |
| Credit Amount Confirmed | `[REQUIRED]` Must equal transaction amount in Section 0 |
| Credit Currency Confirmed | `[REQUIRED]` Must equal currency in Section 0 |
| Journal Reference | `[REQUIRED]` Accounting journal reference at beneficiary bank |
| Document System Reference | `[REQUIRED]` Link or reference to credit evidence document |

> **Prohibited:** Screen captures, oral confirmations, intermediary attestations, or any artefact not issued directly by the receiving bank's core system are not acceptable as standalone credit evidence.

---

## Section 4: Reconciliation Proof

| Field | Value |
|---|---|
| Originator Debit Confirmed | `[REQUIRED]` YES — exact amount and currency confirmed in originating bank's ledger |
| Beneficiary Credit Confirmed | `[REQUIRED]` YES — exact amount and currency confirmed in beneficiary bank's ledger |
| Amounts Match | `[REQUIRED]` YES — debit equals credit to the cent/smallest currency unit |
| Reconciliation Reference | `[REQUIRED]` Reference to reconciliation report in treasury management system |
| Reconciliation Timestamp | `[REQUIRED]` ISO 8601 |
| Nostro/Vostro Discrepancy | `[REQUIRED]` NONE — or if discrepancy exists, full documentation of resolution |

---

## Section 5: Regulatory and Compliance Confirmation

| Field | Value |
|---|---|
| AML Screen Status | `[REQUIRED]` CLEARED — Reference: `[AML screening reference number]` |
| AML Screening System | `[REQUIRED]` Name and version of AML screening system used |
| AML Screening Timestamp | `[REQUIRED]` ISO 8601 |
| Sanctions Screen Status | `[REQUIRED]` CLEARED — Reference: `[Sanctions screening reference number]` |
| Sanctions List Version | `[REQUIRED]` Date of the sanctions list version applied |
| Sanctions Screening Timestamp | `[REQUIRED]` ISO 8601 |
| KYC Status — Originator | `[REQUIRED]` VERIFIED / ENHANCED_DUE_DILIGENCE |
| KYC Status — Beneficiary | `[REQUIRED]` VERIFIED / ENHANCED_DUE_DILIGENCE |
| KYC Last Reviewed | `[REQUIRED]` Date of most recent KYC review for both parties |
| Economic Purpose | `[REQUIRED]` Documented economic purpose (max 140 chars) |
| Source of Funds Reference | `[REQUIRED]` Reference to source-of-funds documentation |
| Regulatory Flags | `[REQUIRED]` NONE — or full details of any flags and their resolution |
| Compliance Officer Sign-Off | `[REQUIRED]` Name, title, employee ID, and timestamp of compliance officer approving this pack |

---

## Section 6: Governance Approvals

| Field | Value |
|---|---|
| KoreNet Compliance Approval Ref | `[REQUIRED]` Reference to the approval artefact stored in KoreNet events (correlationId of the ComplianceApproved event) |
| Approval Channel | `[REQUIRED]` Teams / Email — channel used for human approval request |
| Approval Decision | `[REQUIRED]` APPROVED / REJECTED |
| Approving Officer | `[REQUIRED]` Name, title, employee ID |
| Approval Timestamp | `[REQUIRED]` ISO 8601 |
| Risk Classification | `[REQUIRED]` LOW / MEDIUM / HIGH / CRITICAL |
| Treasury Mandate Limit Verified | `[REQUIRED]` YES — transaction amount is within approved treasury mandate |
| Escalation Required | `[REQUIRED]` YES / NO — if YES, details of escalation path and outcome |

---

## Section 7: Audit Artefacts and Chain of Custody

| Artefact | Reference | System | Timestamp |
|---|---|---|---|
| KoreNet PaymentCommand Event | `[correlationId]` | Azure Service Bus + Log Analytics | `[ISO 8601]` |
| KoreNet Executor Logic App Run | `[workflowRunId]` | Azure Logic Apps run history | `[ISO 8601]` |
| KoreNet Audit Log Entry | `[eventId]` | Azure Log Analytics / Sentinel | `[ISO 8601]` |
| Core Banking Debit Entry | See Section 2 | Originating bank core system | See Section 2 |
| Core Banking Credit Entry | See Section 3 | Beneficiary bank core system | See Section 3 |
| SARB Settlement Reference | See Section 1A | SARB SAMOS | See Section 1A |
| SWIFT GPI Tracker Entry | See Section 1B | SWIFT GPI | See Section 1B |
| AML Screening Record | See Section 5 | AML system | See Section 5 |
| Sanctions Screening Record | See Section 5 | Sanctions system | See Section 5 |

> **Retention requirement:** This evidence pack and all referenced artefacts must be retained for a minimum of **7 years** from the value date, in immutable storage (Azure Blob Storage with WORM policy), consistent with POCA and SARB record-keeping requirements.

---

## Completeness Checklist

Before submitting this evidence pack to the compliance register, verify:

- [ ] Section 0 complete — transaction summary matches KoreNet audit log
- [ ] Section 1 complete — rail confirmation matches declared settlement rail; UETR rule enforced
- [ ] Section 2 complete — originating bank debit evidence present and from core banking system
- [ ] Section 3 complete — beneficiary bank credit evidence present and from core banking system
- [ ] Section 4 complete — reconciliation proof shows amounts match; no unresolved discrepancies
- [ ] Section 5 complete — AML, sanctions, KYC all cleared; no open flags
- [ ] Section 6 complete — dual authorisation recorded; compliance officer sign-off obtained
- [ ] Section 7 complete — all digital artefacts referenced with system origin and timestamp
- [ ] No prohibited evidence artefacts used as primary proof (blockchain hash, AI-generated confirmations)
- [ ] Pack reviewed by Compliance Officer
- [ ] Pack stored in document management system with immutability

---

*Evidence packs are legal and regulatory documents. Falsification or omission of required artefacts may constitute a criminal offence under the Financial Intelligence Centre Act (FICA) and the Prevention of Organised Crime Act (POCA). If in doubt, escalate to the Chief Compliance Officer before proceeding.*
