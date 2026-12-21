# KoreNet SARB / SAMOS RTGS + SWIFT Compliance Controls

**Document classification:** Confidential — Internal Use  
**Applicable regulatory frameworks:** SARB Directive 3/2023 (SAMOS participation), SWIFT GPI, FATF Recommendations 16 & 20, POCA / FIC Act (South Africa), Basel III operational risk  
**Owner:** Chief Compliance Officer / Head of Treasury Operations  
**Review cycle:** Annual, or immediately following any material regulatory change  

---

## 1. Purpose and Scope

This document records the compliance controls enforced by the KoreNet AI orchestration platform for all payment and settlement transactions. It is intended to satisfy:

- Internal audit requirements for evidence of control design and operating effectiveness
- External regulatory inspection (SARB, FSCA, FIC)
- Correspondent banking due-diligence questionnaires referencing SWIFT GPI and ISO 20022 adoption

These controls are **not aspirational** — they are hard-coded into the KoreNet Executor Logic App and the event schema validation layer. A transaction that violates any control below will be **rejected with a ComplianceErrorEvent** and will not proceed.

---

## 2. Mandatory Rail Separation Control

### 2.1 Rule

> **Every payment transaction must nominate EXACTLY ONE settlement rail. Mixed-rail narratives are a compliance violation and result in immediate rejection.**

The permitted rails are:

| Rail Identifier | Description | Applicable jurisdiction |
|---|---|---|
| `SAMOS_RTGS` | SARB SAMOS Real-Time Gross Settlement — domestic ZAR high-value | South Africa (ZAR) |
| `SWIFT_MT103` | SWIFT FIN MT103 — cross-border customer credit transfer | International |
| `SWIFT_MX_PACS008` | SWIFT ISO 20022 MX pacs.008 — cross-border (CBPR+ / HVPS+) | International |

### 2.2 Rationale

SARB SAMOS and SWIFT are **architecturally separate** systems with separate legal frameworks, participant agreements, and settlement finality rules. Conflating them in a single transaction narrative or audit trail creates:

- Regulatory ambiguity about which body confers settlement finality
- Difficulty reconstructing the audit trail during dispute resolution
- Risk of false evidence (e.g., presenting a SWIFT MT103 message as proof of SAMOS RTGS settlement)

### 2.3 Machine-Enforced Rule: UETR

| Rail | UETR field | Rule |
|---|---|---|
| `SAMOS_RTGS` | `swiftSupportingFields.uetr` | **MUST be absent.** Presence of a UETR on a SAMOS transaction is a `UETR_PRESENT_ON_SAMOS_RAIL` violation. |
| `SWIFT_MT103` | `swiftSupportingFields.uetr` | **MUST be present.** UUID v4 format enforced by regex `^[0-9a-f]{8}-[0-9a-f]{4}-4[0-9a-f]{3}-[89ab][0-9a-f]{3}-[0-9a-f]{12}$`. Absence is a `UETR_MISSING_ON_SWIFT_RAIL` violation. Invalid format is a `UETR_INVALID_FORMAT` violation. |
| `SWIFT_MX_PACS008` | `swiftSupportingFields.uetr` | **MUST be present.** Same UUID v4 rule as MT103. |

### 2.4 Mixed-Rail Narrative Detection

The Executor Logic App rejects any payload where:

- `settlementRail = SAMOS_RTGS` AND `swiftSupportingFields` is present
- `settlementRail = SWIFT_MT103` or `SWIFT_MX_PACS008` AND `samosSupportingFields` is present
- Remittance information contains both SAMOS-specific identifiers (SARB reference patterns) and SWIFT-specific identifiers (BIC, UETR) simultaneously

Violation code: `MIXED_RAIL_NARRATIVE` or `RAIL_SEPARATION_BREACH`

---

## 3. SAMOS RTGS Evidence Requirements (Domestic ZAR High-Value)

The following evidence artefacts are **mandatory** for any `SAMOS_RTGS` transaction. Absence of any artefact is a compliance hold until evidence is produced.

### 3.1 Treasury Debit Confirmation (Originating Bank)

Must contain:
- Internal deal reference number (originating bank's own system)
- SAMOS queue ID (assigned by the bank's RTGS interface at message submission)
- SARB settlement reference (issued by SAMOS upon settlement acceptance)
- Timestamp in SAST (South Africa Standard Time, UTC+2)

**Prohibited substitutes:** Blockchain hash, proprietary digital ledger entry, AI-generated confirmation, or any artefact not originating from the bank's core banking system.

### 3.2 SARB Settlement Reference

Must contain:
- Official SAMOS transaction number
- Settlement batch ID
- Clearing cycle stamp
- Confirmation of irrevocable settlement finality

**Note:** Settlement finality under SAMOS is irrevocable upon SARB acceptance. The KoreNet platform treats SARB settlement references as the **authoritative proof of finality** for domestic transactions. No other artefact supersedes this.

### 3.3 Receiving Bank Credit Confirmation

Must contain:
- Core banking credit entry reference
- Journal reference
- Ledger timestamp (SAST)

This confirmation must originate from the receiving bank's core banking system. Screen captures, oral confirmations, or intermediary attestations are not acceptable as standalone evidence.

### 3.4 Reconciliation Proof

Confirmation that:
- Debit at originating bank equals credit at receiving bank (ZAR amounts match to cent)
- Both institutions have confirmed the matching in their respective core systems
- No nostro/vostro discrepancy

### 3.5 Prohibited Evidence

The following **may NOT be used as primary proof** of SAMOS RTGS settlement:

- Blockchain or distributed ledger hash (may be referenced as secondary/internal only)
- Proprietary platform ledger entries presented as bank confirmation
- Any artefact not issued by the originating bank, receiving bank, or SARB

---

## 4. SWIFT MT103 / MX Evidence Requirements (Cross-Border)

The following evidence artefacts are **mandatory** for any `SWIFT_MT103` or `SWIFT_MX_PACS008` transaction.

### 4.1 UETR

- Valid UUID v4 (36 characters, 8-4-4-4-12 hyphenated hex)
- Assigned at origination and propagated unchanged through the entire correspondent chain
- Required in the KoreNet event payload (`swiftSupportingFields.uetr`)

### 4.2 FIN Copy Acknowledgement (or Equivalent)

- ACK/NAK from the SWIFT network for MT103 messages, or equivalent confirmation artefact for MX messages
- Must reference the UETR

### 4.3 GPI Tracker Confirmation (or Equivalent Traceability)

- SWIFT GPI tracker status: `ACCC` (Accepted and Completed Credit) or equivalent ISO 20022 status
- If GPI is not available, equivalent traceability artefact demonstrating end-to-end message delivery and credit confirmation

### 4.4 Correspondent Chain Clarity

- All correspondent/intermediary banks in the payment chain must be identified
- Nostro/vostro account involvement must be noted
- `swiftSupportingFields.correspondentBic` must be populated if an intermediary is used

### 4.5 Charges Field Consistency

- `swiftSupportingFields.swiftChargesCode` must be consistent with transaction terms agreed with the client
- Permitted values: `OUR` (originator pays all charges), `SHA` (shared charges), `BEN` (beneficiary pays all charges)

### 4.6 Prohibited Evidence

The following are not acceptable as standalone evidence for SWIFT transactions:

- Fictional overlay system names or proprietary network labels presented as bank confirmation
- Unverified MT103 drafts not bearing a valid SWIFT authentication header
- AI-generated payment confirmations without traceable originating bank records

---

## 5. AML, Source of Funds, and Sanctions Controls

Required for all Payment and Settlement commands (embedded in `kycAml` payload section):

| Control | Field | Rule |
|---|---|---|
| AML screening | `amlScreeningRef` | Required. Reference to AML screening result in compliance system. |
| Sanctions screening | `sanctionsScreeningRef` | Required. Transaction blocked if any party is on a designated list. |
| KYC status | `kycStatus` | Must be `VERIFIED` or `ENHANCED_DUE_DILIGENCE`. `PENDING_REVIEW` triggers compliance hold. |
| Economic purpose | `economicPurpose` | Required for large-value transfers. Documented economic purpose of the transfer (max 140 chars). |
| Source of funds | `sourcesOfFundsRef` | Required for large-value transfers. Reference to source-of-funds documentation. |

---

## 6. Dual Authorisation (4-Eyes Principle)

Required for all Payment and Settlement commands (embedded in `dualAuth` payload section):

| Control | Field | Rule |
|---|---|---|
| First approver | `firstApproverRef` | UPN or employee ID of authorising officer 1. |
| Second approver | `secondApproverRef` | Must differ from `firstApproverRef`. |
| Approval timestamp | `approvalTimestamp` | ISO 8601 with timezone. Must precede command `issuedAt`. |
| Treasury mandate | `treasuryMandateRef` | Reference to the treasury mandate authorising the limit. |
| Risk classification | `riskClassification` | `LOW`, `MEDIUM`, `HIGH`, or `CRITICAL`. |

---

## 7. Governance: KoreNet Platform Role

KoreNet is an **orchestration and intent-routing platform**. It does not:

- Hold, control, or move client funds
- Confer settlement authority
- Replace the obligations of regulated banks under the Banks Act, SARB directives, or SWIFT membership rules

Settlement authority remains exclusively with:
- **SARB SAMOS participants** for domestic ZAR RTGS settlement
- **SWIFT member institutions** and their correspondent banks for cross-border transfers

KoreNet's role is to enforce the controls above at the intent layer before any instruction reaches a regulated settlement system.

---

## 8. Violation Codes and Responses

| Violation code | Control breached | Response |
|---|---|---|
| `RAIL_SEPARATION_BREACH` | §2.1 Rail separation | HARD STOP. ComplianceErrorEvent. No continuation. |
| `UETR_MISSING_ON_SWIFT_RAIL` | §2.3 UETR rule | HARD STOP. ComplianceErrorEvent. |
| `UETR_PRESENT_ON_SAMOS_RAIL` | §2.3 UETR rule | HARD STOP. ComplianceErrorEvent. |
| `UETR_INVALID_FORMAT` | §2.3 UETR rule | HARD STOP. ComplianceErrorEvent. |
| `MIXED_RAIL_NARRATIVE` | §2.4 Mixed-rail detection | HARD STOP. ComplianceErrorEvent. |
| `SCHEMA_VALIDATION_FAILURE` | §event-schemas.json | HARD STOP. ComplianceErrorEvent. |
| `KYC_NOT_VERIFIED` | §5 KYC | Compliance hold. Compliance-Approval workflow triggered. |
| `SANCTIONS_FLAG` | §5 Sanctions | HARD STOP. ComplianceErrorEvent. Immediate escalation. |
| `AML_FLAG` | §5 AML | HARD STOP. ComplianceErrorEvent. Immediate escalation. |
| `DUAL_AUTH_MISSING` | §6 Dual authorisation | HARD STOP. ComplianceErrorEvent. |
| `EVIDENCE_PACK_INCOMPLETE` | §3 / §4 Evidence requirements | Compliance hold. Compliance-Approval workflow triggered. |

---

*This document must be reviewed and re-approved by the CCO and Head of Treasury Operations annually. Any amendment must be version-controlled in the repository with an updated review date.*
