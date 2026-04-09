# FICA/POPIA Compliance Implementation Specification

## KoreNet FNB Banking Integration — Layer 6 Remediation

**Version:** 7.7.7  
**Date:** March 2026  
**Status:** DRAFT — Requires CCO/DPO Sign-off  
**Classification:** CONFIDENTIAL — Kore Collective Internal  

---

## Table of Contents

1. [Executive Summary](#1-executive-summary)
2. [Regulatory Obligations](#2-regulatory-obligations)
3. [FICA Implementation](#3-fica-implementation)
4. [POPIA Implementation](#4-popia-implementation)
5. [SARB Circular 9/2020 Compliance](#5-sarb-circular-92020-compliance)
6. [Banks Act 94 of 1990](#6-banks-act-94-of-1990)
7. [Database Schemas](#7-database-schemas)
8. [API Specifications](#8-api-specifications)
9. [Third-Party Integrations](#9-third-party-integrations)
10. [Implementation Roadmap](#10-implementation-roadmap)
11. [Appendix: Templates & Forms](#11-appendix-templates--forms)

---

## 1. Executive Summary

This specification defines the complete compliance implementation required for KoreNet's FNB Corporate Banking integration. The current assessment scores Layer 6 (Compliance) at **15% — CRITICAL GAP**. This document provides actionable technical specifications to achieve full regulatory compliance across four South African regulatory frameworks.

### Critical Compliance Gaps

| Regulation | Current Status | Risk Level | Remediation Priority |
|-----------|---------------|------------|---------------------|
| **FICA** (Financial Intelligence Centre Act) | NOT IMPLEMENTED | CRIMINAL LIABILITY | P0 — Immediate |
| **POPIA** (Protection of Personal Information Act) | NOT COMPLIANT | R10M+ FINE | P0 — Immediate |
| **SARB Circular 9/2020** | PARTIAL (audit trails exist, not immutable) | R5M+ FINE | P1 — Week 2 |
| **Banks Act 94 of 1990** | NOT COMPLIANT (no FNB outsourcing agreement) | PROJECT HALT | P0 — Immediate |

### Compliance Investment Summary

| Component | Effort | Cost | Dependencies |
|-----------|--------|------|-------------|
| FICA Implementation | 4 weeks | R800K | LexisNexis/Refinitiv integration |
| POPIA Registration & Compliance | 3 weeks | R500K | External DPO consultant |
| SARB Circular 9 Attestation | 2 weeks | R400K | Immutable audit storage (Layer 1) |
| Banks Act Compliance | 2 weeks | R300K | FNB legal agreement |
| **Total** | **5-7 weeks** | **R2M** | |

---

## 2. Regulatory Obligations

### 2.1 FICA — Financial Intelligence Centre Act 38 of 2001

**Applicable Sections:**
- **Section 21**: Customer due diligence (CDD) — verify identity of all beneficiaries
- **Section 21A**: Enhanced due diligence for high-risk transactions
- **Section 22**: Record-keeping — 5 years minimum from date of transaction
- **Section 28**: Suspicious transaction reporting (STR) to FIC
- **Section 28A**: Terrorist property reporting (TPR)
- **Section 29**: Cash threshold reporting (CTR) — transactions ≥ R24,999.99

**KoreNet Obligations:**
1. Verify the identity of every beneficiary before payment initiation
2. Screen all beneficiaries against Politically Exposed Persons (PEP) lists
3. Monitor transactions for suspicious activity patterns
4. Report suspicious transactions to FIC within prescribed timeframes
5. Report cash transactions above R24,999.99 threshold
6. Maintain records for 5 years from transaction date

### 2.2 POPIA — Protection of Personal Information Act 4 of 2013

**Applicable Sections:**
- **Section 8**: Conditions for lawful processing
- **Section 11**: Consent requirements
- **Section 12**: Collection directly from data subject
- **Section 14**: Retention limitation — only as long as necessary
- **Section 19**: Security safeguards — appropriate technical measures
- **Section 22**: Notification of security compromise — within 72 hours
- **Section 23**: Information Officer registration with regulator

**KoreNet Obligations:**
1. Register with Information Regulator as data controller
2. Appoint Data Protection Officer (DPO)
3. Implement consent management for beneficiary data processing
4. Encrypt all personal information (AES-256 at rest, TLS 1.3 in transit)
5. Implement data subject access request (DSAR) procedures
6. Establish 72-hour breach notification procedure
7. Conduct Data Protection Impact Assessment (DPIA) for FNB integration

### 2.3 SARB Circular 9/2020 — Payment System Requirements

**Requirements:**
- System integrity for payment processing
- Transaction finality confirmation
- Settlement risk management
- Immutable audit trail (7 years minimum)
- Daily reconciliation with bank statements
- Real-time fraud detection mechanisms

### 2.4 Banks Act 94 of 1990 — Outsourcing Requirements

**Requirements:**
- Written outsourcing agreement with FNB
- FNB approval for technology integration
- Business continuity plan
- Key person risk documentation
- System availability ≥ 99.5%

---

## 3. FICA Implementation

### 3.1 Beneficiary Verification Pipeline

```
PAYMENT REQUEST RECEIVED
        │
        ▼
┌─────────────────────────────────────┐
│  STEP 1: IDENTITY VERIFICATION      │
│  • Name matching (fuzzy + exact)    │
│  • ID number validation             │
│  • Company registration check       │
│  • Account holder verification      │
│    (via FNB AVS API)                │
└─────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────┐
│  STEP 2: PEP SCREENING              │
│  • LexisNexis WorldCheck scan       │
│  • Local PEP database check         │
│  • Sanction list screening          │
│    (OFAC, EU, UN, SARB)             │
└─────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────┐
│  STEP 3: RISK SCORING               │
│  • Transaction amount threshold     │
│  • Beneficiary risk profile         │
│  • Country risk assessment          │
│  • Historical pattern analysis      │
│  • Velocity checks                  │
└─────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────┐
│  STEP 4: DECISION ENGINE            │
│  • AUTO_APPROVE: Low risk           │
│  • MANUAL_REVIEW: Medium risk       │
│  • AUTO_REJECT: High risk / PEP hit │
│  • ESCALATE: Threshold breach       │
└─────────────────────────────────────┘
        │
        ▼
┌─────────────────────────────────────┐
│  STEP 5: AUDIT & REPORTING          │
│  • Log verification result          │
│  • Generate evidence pack           │
│  • File STR if suspicious           │
│  • File CTR if ≥ R24,999.99        │
└─────────────────────────────────────┘
```

### 3.2 Suspicious Transaction Monitoring

**Automated Detection Rules:**

| Rule ID | Description | Threshold | Action |
|---------|-------------|-----------|--------|
| STR-001 | Unusual transaction amount | > 3x average | FLAG + MANUAL_REVIEW |
| STR-002 | Rapid successive payments | > 5 in 1 hour to same beneficiary | FLAG + ESCALATE |
| STR-003 | Round amount structuring | Multiple transactions just below R24,999.99 | AUTO_REPORT to FIC |
| STR-004 | New beneficiary + high value | First payment > R100K | MANUAL_REVIEW |
| STR-005 | Cross-border risk | Payment to high-risk jurisdiction | ENHANCED_DUE_DILIGENCE |
| STR-006 | Dormant account activity | No activity > 90 days, then large payment | FLAG + MANUAL_REVIEW |
| STR-007 | Mismatched beneficiary | Name mismatch > 20% fuzzy score | AUTO_REJECT |
| STR-008 | PEP match | Any PEP list hit | ESCALATE to Compliance Officer |

### 3.3 Cash Threshold Reporting

**Automatic CTR Filing Criteria:**
- Single transaction ≥ R24,999.99
- Aggregated transactions to same beneficiary within 24 hours ≥ R24,999.99
- Cross-border payment of any amount (SARB Exchange Control requirement)

**CTR Filing Process:**
1. System automatically detects threshold breach
2. Generates CTR in FIC-prescribed XML format
3. Submits via FIC goAML portal API (https://goweb.fic.gov.za)
4. Logs filing reference and confirmation
5. Stores CTR record for 5 years (FICA Section 22)

---

## 4. POPIA Implementation

### 4.1 Consent Management Framework

**Consent Collection Points:**
1. Beneficiary registration — consent to process banking details
2. Payment initiation — consent to share data with FNB
3. PEP/sanctions screening — consent to background checks
4. Audit trail storage — consent to retain transaction records

**Consent Record Structure:**
```json
{
  "consentId": "uuid",
  "dataSubjectId": "beneficiary-uuid",
  "purpose": "FNB_PAYMENT_PROCESSING",
  "consentType": "EXPLICIT",
  "collectionMethod": "ELECTRONIC_FORM",
  "consentText": "I consent to Kore Collective processing my banking details for payment via FNB...",
  "grantedAt": "2026-03-22T00:00:00Z",
  "expiresAt": null,
  "revokedAt": null,
  "legalBasis": "POPIA_S11_CONSENT",
  "dataCategories": ["BANKING_DETAILS", "IDENTITY", "TRANSACTION_HISTORY"],
  "thirdPartySharing": ["FNB_CORPORATE_BANKING", "FIC_REPORTING"],
  "ipAddress": "masked",
  "userAgent": "masked"
}
```

### 4.2 Data Subject Access Request (DSAR) Procedure

**Response Timeline:** 30 days (POPIA Section 23)

**DSAR Workflow:**
1. Receive request via compliance@korecollective.co.za or API endpoint
2. Verify identity of requester (prevent unauthorized disclosure)
3. Search all KoreNet databases for subject data:
   - `korenet_persistence` — transaction records
   - `korenet_onboarding` — banking details
   - `korenet_fabric` — audit trail
   - FNB audit storage (WORM) — immutable records
4. Compile data inventory report
5. Redact third-party personal information
6. Deliver to data subject in machine-readable format (JSON/CSV)
7. Log DSAR completion in compliance register

### 4.3 Breach Notification Procedure

**72-Hour Notification Timeline:**

| Hour | Action | Owner |
|------|--------|-------|
| 0 | Breach detected — Sentinel alert | SOC Team |
| 0-1 | Initial assessment — scope, impact, data affected | CISO |
| 1-4 | Contain breach — isolate affected systems | Engineering |
| 4-12 | Full investigation — root cause, affected subjects | Forensics |
| 12-24 | Draft notification to Information Regulator | DPO |
| 24-48 | Draft notification to affected data subjects | DPO + Legal |
| 48-72 | Submit notifications to Regulator and subjects | DPO |
| 72+ | Post-incident review and remediation | All |

### 4.4 Data Protection Impact Assessment (DPIA)

**DPIA Required For:**
- FNB Open Banking API integration (high-risk processing)
- Beneficiary verification pipeline (automated decision-making)
- PEP/sanctions screening (special category data processing)
- Cross-border data transfers (if FNB processes data outside SA)

**DPIA Template Sections:**
1. Processing description and purpose
2. Necessity and proportionality assessment
3. Risk identification and scoring (likelihood × impact)
4. Mitigation measures for each identified risk
5. DPO consultation record
6. Regulator consultation (if high residual risk)

---

## 5. SARB Circular 9/2020 Compliance

### 5.1 Immutable Audit Trail Requirements

**Storage Architecture:**
- Azure Blob Storage with WORM (Write Once Read Many) immutability policy
- 2,555-day (7-year) retention period — locked immutability policy
- Geo-Zone Redundant Storage (GZRS) for disaster recovery
- Quarterly cryptographic integrity verification

**Audit Record Categories:**

| Category | Retention | Storage | Integrity Check |
|----------|-----------|---------|-----------------|
| Payment requests | 7 years | WORM Blob | SHA-256 chain |
| FNB API responses | 7 years | WORM Blob | SHA-256 chain |
| Beneficiary verifications | 7 years | WORM Blob | SHA-256 chain |
| Reconciliation reports | 7 years | WORM Blob | SHA-256 chain |
| Consent records | Duration of consent + 5 years | WORM Blob | SHA-256 chain |
| STR/CTR filings | 5 years (FICA) | WORM Blob | SHA-256 chain |

### 5.2 Daily Reconciliation Requirements

**Automated Reconciliation Pipeline:**
1. **06:00 SAST** — Pull FNB bank statement via API (`/accounts/{id}/statements`)
2. **06:15 SAST** — Match KoreNet payment records against FNB statement entries
3. **06:30 SAST** — Identify discrepancies (amount mismatch, missing entries, duplicates)
4. **06:45 SAST** — Generate reconciliation report with discrepancy details
5. **07:00 SAST** — Auto-file reconciliation report to WORM audit storage
6. **07:00 SAST** — Alert Ops team if discrepancies exceed threshold (> 0.01% by value)

**Reconciliation Matching Rules:**
- Match by UETR (primary key)
- Match by amount + date + reference (fallback)
- Flag duplicates (same UETR appearing twice)
- Flag orphans (in FNB but not in KoreNet, or vice versa)

### 5.3 Settlement Finality Confirmation

Each payment must have documented settlement finality:
1. FNB returns `status: "SETTLED"` with settlement date
2. KoreNet logs settlement confirmation with UETR and SARB reference
3. Reconciliation confirms settlement against bank statement
4. Settlement finality record stored in WORM audit storage

---

## 6. Banks Act 94 of 1990

### 6.1 FNB Outsourcing Agreement Requirements

**Mandatory Agreement Clauses:**
1. Service level agreement (SLA) with uptime commitments (≥ 99.5%)
2. Data protection obligations aligned with POPIA
3. Right to audit by FNB and SARB
4. Incident notification obligations (within 24 hours)
5. Business continuity and disaster recovery provisions
6. Exit strategy and data migration plan
7. Subcontracting restrictions
8. Intellectual property ownership
9. Liability and indemnification
10. Dispute resolution mechanism

### 6.2 Business Continuity Plan

**RPO/RTO Targets:**
- Recovery Point Objective (RPO): < 15 minutes
- Recovery Time Objective (RTO): < 4 hours
- Annual DR test: Full failover simulation

**BCP Test Schedule:**
- Quarterly: Tabletop exercise
- Semi-annually: Partial failover test
- Annually: Full DR simulation with FNB coordination

---

## 7. Database Schemas

### 7.1 Beneficiary Register

**Database:** `korenet_persistence`  
**Table:** `fnb_beneficiaries`

```sql
CREATE TABLE fnb_beneficiaries (
    id                      UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    account_number_hash     VARCHAR(64) NOT NULL,  -- SHA-256 hash (never store plaintext)
    account_number_masked   VARCHAR(20) NOT NULL,   -- Last 4 digits visible
    branch_code             VARCHAR(10) NOT NULL,
    account_holder_name     VARCHAR(200) NOT NULL,
    account_type            VARCHAR(20) NOT NULL DEFAULT 'CHEQUE',
    beneficiary_type        VARCHAR(20) NOT NULL DEFAULT 'COMPANY',
    
    -- FICA Verification
    fica_status             VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    fica_verified_at        TIMESTAMPTZ,
    fica_verified_by        VARCHAR(100),
    fica_verification_method VARCHAR(50),
    fica_evidence_ref       VARCHAR(200),
    
    -- PEP Screening
    pep_status              VARCHAR(30) NOT NULL DEFAULT 'NOT_SCREENED',
    pep_screened_at         TIMESTAMPTZ,
    pep_screening_provider  VARCHAR(50),
    pep_match_score         DECIMAL(5,2),
    pep_review_outcome      VARCHAR(30),
    
    -- Sanctions Screening
    sanctions_status        VARCHAR(30) NOT NULL DEFAULT 'NOT_SCREENED',
    sanctions_screened_at   TIMESTAMPTZ,
    sanctions_lists_checked VARCHAR(500),  -- comma-separated: OFAC,EU,UN,SARB
    
    -- Risk Assessment
    risk_score              DECIMAL(5,2) DEFAULT 0.00,
    risk_category           VARCHAR(20) DEFAULT 'LOW',
    country_risk            VARCHAR(10),
    
    -- POPIA Consent
    consent_id              UUID,
    consent_granted_at      TIMESTAMPTZ,
    consent_purpose         VARCHAR(100),
    
    -- Metadata
    created_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    updated_at              TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    created_by              VARCHAR(100) NOT NULL,
    is_active               BOOLEAN NOT NULL DEFAULT TRUE,
    
    CONSTRAINT chk_fica_status CHECK (fica_status IN ('PENDING', 'VERIFIED', 'FAILED', 'EXPIRED', 'MANUAL_REVIEW')),
    CONSTRAINT chk_pep_status CHECK (pep_status IN ('NOT_SCREENED', 'CLEAR', 'MATCH', 'FALSE_POSITIVE', 'ESCALATED')),
    CONSTRAINT chk_sanctions_status CHECK (sanctions_status IN ('NOT_SCREENED', 'CLEAR', 'MATCH', 'ESCALATED')),
    CONSTRAINT chk_risk_category CHECK (risk_category IN ('LOW', 'MEDIUM', 'HIGH', 'CRITICAL', 'BLOCKED'))
);

CREATE INDEX idx_beneficiary_account_hash ON fnb_beneficiaries(account_number_hash);
CREATE INDEX idx_beneficiary_fica_status ON fnb_beneficiaries(fica_status);
CREATE INDEX idx_beneficiary_pep_status ON fnb_beneficiaries(pep_status);
CREATE INDEX idx_beneficiary_risk ON fnb_beneficiaries(risk_category);
```

### 7.2 Verification Log

**Database:** `korenet_persistence`  
**Table:** `fnb_verification_log`

```sql
CREATE TABLE fnb_verification_log (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    beneficiary_id      UUID NOT NULL REFERENCES fnb_beneficiaries(id),
    verification_type   VARCHAR(30) NOT NULL,  -- IDENTITY, PEP, SANCTIONS, ACCOUNT
    provider            VARCHAR(50) NOT NULL,   -- LEXISNEXIS, REFINITIV, FNB_AVS
    request_payload_hash VARCHAR(64) NOT NULL,  -- SHA-256 of request (no PII stored)
    response_status     VARCHAR(30) NOT NULL,
    response_code       VARCHAR(20),
    match_score         DECIMAL(5,2),
    processing_time_ms  INTEGER,
    
    -- Immutable audit fields
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    integrity_hash      VARCHAR(64) NOT NULL,   -- SHA-256(all fields)
    
    CONSTRAINT chk_verification_type CHECK (verification_type IN ('IDENTITY', 'PEP', 'SANCTIONS', 'ACCOUNT', 'ENHANCED_DD'))
);

CREATE INDEX idx_verification_beneficiary ON fnb_verification_log(beneficiary_id);
CREATE INDEX idx_verification_type ON fnb_verification_log(verification_type, created_at);
```

### 7.3 Consent Records

**Database:** `korenet_persistence`  
**Table:** `fnb_consent_records`

```sql
CREATE TABLE fnb_consent_records (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    data_subject_id     UUID NOT NULL,          -- References beneficiary or user
    data_subject_type   VARCHAR(30) NOT NULL,    -- BENEFICIARY, USER, CORPORATE
    consent_purpose     VARCHAR(100) NOT NULL,
    consent_type        VARCHAR(30) NOT NULL DEFAULT 'EXPLICIT',
    legal_basis         VARCHAR(50) NOT NULL,    -- POPIA_S11_CONSENT, POPIA_S11_CONTRACT, etc.
    
    consent_text        TEXT NOT NULL,
    data_categories     TEXT NOT NULL,            -- JSON array of data categories
    third_party_sharing TEXT,                     -- JSON array of third parties
    
    granted_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    expires_at          TIMESTAMPTZ,
    revoked_at          TIMESTAMPTZ,
    revocation_reason   TEXT,
    
    collection_method   VARCHAR(50) NOT NULL,     -- ELECTRONIC_FORM, API, VERBAL
    
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    integrity_hash      VARCHAR(64) NOT NULL,
    
    CONSTRAINT chk_consent_type CHECK (consent_type IN ('EXPLICIT', 'IMPLIED', 'OPT_IN', 'OPT_OUT')),
    CONSTRAINT chk_collection_method CHECK (collection_method IN ('ELECTRONIC_FORM', 'API', 'VERBAL', 'WRITTEN'))
);

CREATE INDEX idx_consent_subject ON fnb_consent_records(data_subject_id, data_subject_type);
CREATE INDEX idx_consent_purpose ON fnb_consent_records(consent_purpose);
CREATE INDEX idx_consent_active ON fnb_consent_records(data_subject_id) WHERE revoked_at IS NULL AND (expires_at IS NULL OR expires_at > NOW());
```

### 7.4 Suspicious Transaction Reports

**Database:** `korenet_persistence`  
**Table:** `fnb_suspicious_reports`

```sql
CREATE TABLE fnb_suspicious_reports (
    id                  UUID PRIMARY KEY DEFAULT gen_random_uuid(),
    report_type         VARCHAR(10) NOT NULL,    -- STR, CTR, TPR
    
    -- Transaction details
    transaction_id      VARCHAR(100),
    uetr                VARCHAR(36),
    amount              DECIMAL(18,2) NOT NULL,
    currency            VARCHAR(3) NOT NULL DEFAULT 'ZAR',
    beneficiary_id      UUID REFERENCES fnb_beneficiaries(id),
    
    -- Detection
    detection_rule_id   VARCHAR(20) NOT NULL,
    detection_score     DECIMAL(5,2),
    detection_reason    TEXT NOT NULL,
    detected_at         TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    
    -- Review
    review_status       VARCHAR(30) NOT NULL DEFAULT 'PENDING',
    reviewed_by         VARCHAR(100),
    reviewed_at         TIMESTAMPTZ,
    review_outcome      VARCHAR(30),
    review_notes        TEXT,
    
    -- FIC Filing
    fic_filing_status   VARCHAR(30) DEFAULT 'NOT_FILED',
    fic_reference       VARCHAR(100),
    fic_filed_at        TIMESTAMPTZ,
    fic_acknowledgement VARCHAR(200),
    
    -- Metadata
    created_at          TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    integrity_hash      VARCHAR(64) NOT NULL,
    
    CONSTRAINT chk_report_type CHECK (report_type IN ('STR', 'CTR', 'TPR')),
    CONSTRAINT chk_review_status CHECK (review_status IN ('PENDING', 'UNDER_REVIEW', 'APPROVED', 'DISMISSED', 'ESCALATED')),
    CONSTRAINT chk_fic_status CHECK (fic_filing_status IN ('NOT_FILED', 'PENDING', 'FILED', 'ACKNOWLEDGED', 'REJECTED'))
);

CREATE INDEX idx_suspicious_type ON fnb_suspicious_reports(report_type, created_at);
CREATE INDEX idx_suspicious_review ON fnb_suspicious_reports(review_status);
CREATE INDEX idx_suspicious_fic ON fnb_suspicious_reports(fic_filing_status);
```

---

## 8. API Specifications

### 8.1 Beneficiary Verification Endpoint

```
POST /api/v1/fnb/beneficiaries/verify
Authorization: Bearer <JWT>
X-LICK-Sig: <HMAC-SHA256>
Content-Type: application/json

Request:
{
  "accountNumber": "62xxxxxxxx12",
  "branchCode": "250655",
  "accountHolderName": "Kore Collective (Pty) Ltd",
  "idNumber": "optional-for-individuals",
  "companyRegistration": "optional-for-companies",
  "verificationType": "FULL"  // FULL | BASIC | ENHANCED
}

Response (200):
{
  "beneficiaryId": "uuid",
  "verified": true,
  "ficaStatus": "VERIFIED",
  "pepStatus": "CLEAR",
  "sanctionsStatus": "CLEAR",
  "riskScore": 12.5,
  "riskCategory": "LOW",
  "verificationTimestamp": "2026-03-22T00:00:00Z",
  "consentRequired": true,
  "consentUrl": "/api/v1/fnb/consent/request/uuid"
}

Response (422):
{
  "error": "FICA_VERIFICATION_FAILED",
  "details": {
    "pepMatch": true,
    "pepMatchDetails": "Subject matches PEP list entry",
    "action": "MANUAL_REVIEW_REQUIRED"
  }
}
```

### 8.2 Payment Initiation Endpoint

```
POST /api/v1/fnb/payments
Authorization: Bearer <JWT>
X-LICK-Sig: <HMAC-SHA256>
X-Idempotency-Key: <unique-key>
Content-Type: application/json

Request:
{
  "beneficiaryId": "uuid",  // Must be FICA-verified
  "amount": 50000.00,
  "currency": "ZAR",
  "reference": "KORE-INV-2026-001",
  "paymentType": "DOMESTIC",
  "purposeCode": "SUPP",
  "dualApproval": {
    "initiator": "user-uuid-1",
    "approver": "user-uuid-2"  // Required for amounts > R500K
  }
}

Response (201):
{
  "paymentId": "uuid",
  "fnbTransactionId": "FNB-TXN-123456",
  "uetr": "97ed4827-7b6f-4491-a06f-b548d5a7512d",
  "status": "PROCESSING",
  "sarbReference": "SARB-2026-XXXX",
  "estimatedSettlement": "2026-03-22T16:00:00Z",
  "auditTrailRef": "audit-uuid",
  "complianceChecks": {
    "ficaVerified": true,
    "pepClear": true,
    "sanctionsClear": true,
    "ctrFiled": true,
    "dualApprovalObtained": true
  }
}
```

### 8.3 Consent Management Endpoint

```
POST /api/v1/fnb/consent/grant
Authorization: Bearer <JWT>
Content-Type: application/json

Request:
{
  "dataSubjectId": "beneficiary-uuid",
  "purpose": "FNB_PAYMENT_PROCESSING",
  "dataCategories": ["BANKING_DETAILS", "IDENTITY"],
  "thirdPartySharing": ["FNB_CORPORATE_BANKING", "FIC_REPORTING"],
  "consentMethod": "ELECTRONIC_FORM"
}

Response (201):
{
  "consentId": "uuid",
  "status": "GRANTED",
  "grantedAt": "2026-03-22T00:00:00Z",
  "legalBasis": "POPIA_S11_CONSENT"
}
```

### 8.4 DSAR Request Endpoint

```
POST /api/v1/fnb/dsar/request
Authorization: Bearer <JWT>
Content-Type: application/json

Request:
{
  "requestType": "ACCESS",  // ACCESS | RECTIFICATION | ERASURE | PORTABILITY
  "dataSubjectEmail": "subject@example.com",
  "identityVerification": {
    "method": "ID_NUMBER",
    "value": "encrypted-id-number"
  }
}

Response (202):
{
  "dsarId": "uuid",
  "status": "RECEIVED",
  "estimatedCompletionDate": "2026-04-21T00:00:00Z",
  "referenceNumber": "DSAR-2026-0001"
}
```

### 8.5 Suspicious Transaction Report Endpoint

```
POST /api/v1/fnb/compliance/str
Authorization: Bearer <JWT>
X-LICK-Sig: <HMAC-SHA256>
Content-Type: application/json

Request:
{
  "transactionId": "uuid",
  "reportType": "STR",
  "detectionRuleId": "STR-001",
  "reason": "Transaction amount exceeds 3x historical average",
  "recommendedAction": "MANUAL_REVIEW"
}

Response (201):
{
  "reportId": "uuid",
  "status": "PENDING_REVIEW",
  "assignedTo": "compliance-officer",
  "escalationDeadline": "2026-03-23T00:00:00Z"
}
```

### 8.6 Reconciliation Status Endpoint

```
GET /api/v1/fnb/reconciliation/daily/{date}
Authorization: Bearer <JWT>
X-LICK-Sig: <HMAC-SHA256>

Response (200):
{
  "reconciliationDate": "2026-03-22",
  "status": "COMPLETED",
  "summary": {
    "totalTransactions": 156,
    "matchedTransactions": 155,
    "discrepancies": 1,
    "totalValueMatched": 4500000.00,
    "discrepancyValue": 250.00
  },
  "discrepancies": [
    {
      "uetr": "97ed4827-...",
      "type": "AMOUNT_MISMATCH",
      "korenetAmount": 50000.00,
      "fnbAmount": 49750.00,
      "difference": 250.00,
      "resolution": "PENDING"
    }
  ],
  "auditTrailRef": "audit-uuid",
  "integrityHash": "sha256-hash"
}
```

### 8.7 Compliance Dashboard Endpoint

```
GET /api/v1/fnb/compliance/dashboard
Authorization: Bearer <JWT>

Response (200):
{
  "ficaCompliance": {
    "totalBeneficiaries": 342,
    "verified": 340,
    "pendingVerification": 2,
    "expiredVerification": 0,
    "complianceRate": 99.42
  },
  "popiaCompliance": {
    "activeConsents": 340,
    "expiredConsents": 0,
    "pendingDSARs": 0,
    "breachesLast30Days": 0
  },
  "transactionMonitoring": {
    "totalTransactionsToday": 45,
    "flaggedTransactions": 2,
    "pendingSTRs": 1,
    "filedSTRs": 12,
    "ctrFiledToday": 3
  },
  "reconciliation": {
    "lastReconciliation": "2026-03-22T07:00:00Z",
    "status": "MATCHED",
    "discrepancyRate": 0.003
  }
}
```

---

## 9. Third-Party Integrations

### 9.1 LexisNexis WorldCheck

**Purpose:** PEP screening, sanctions screening, adverse media monitoring

**Integration Method:** REST API  
**Endpoint:** `https://api.worldcheck.refinitiv.com/v2`  
**Authentication:** API key + HMAC signature

**Screening Types:**
- Individual screening (CDD)
- Entity screening (corporate beneficiaries)
- Batch screening (bulk beneficiary onboarding)
- Ongoing monitoring (continuous screening alerts)

**Data Points Checked:**
- Politically Exposed Persons (PEP) — global coverage
- Sanctions lists (OFAC, EU, UN, SARB, UK HMT)
- Law enforcement watchlists
- Adverse media
- State-owned enterprises

**SLA Requirements:**
- Real-time screening: < 3 seconds response
- Batch screening: < 1 hour for 1,000 records
- Ongoing monitoring: Daily refresh

**Estimated Cost:** R300K/year (volume-based pricing)

### 9.2 Refinitiv World-Check One

**Purpose:** Enhanced due diligence for high-risk beneficiaries

**Integration Method:** REST API  
**Endpoint:** `https://api-worldcheck.refinitiv.com/v2`

**Use Cases:**
- Enhanced DD for PEP matches requiring investigation
- Adverse media deep-dive
- Beneficial ownership verification
- Related entity mapping

**Estimated Cost:** R200K/year (case-based pricing)

### 9.3 FIC goAML Portal

**Purpose:** Filing STR, CTR, and TPR reports to Financial Intelligence Centre

**Integration Method:** XML file upload via secure portal  
**Portal:** `https://goweb.fic.gov.za`

**Filing Types:**
- **STR** (Suspicious Transaction Report) — Section 29 FICA
- **CTR** (Cash Threshold Report) — Section 28 FICA (≥ R24,999.99)
- **TPR** (Terrorist Property Report) — Section 28A FICA

**Filing Deadlines:**
- STR: As soon as possible after detection (no specific deadline, but within days)
- CTR: Within 2 business days of transaction
- TPR: Immediately upon identification

### 9.4 FNB Account Verification Service (AVS)

**Purpose:** Verify beneficiary account details with FNB before payment

**Integration:** Part of FNB Open Banking API v1  
**Endpoint:** `POST /open-banking/v1/beneficiaries/verify`

**Verification Checks:**
- Account number validity
- Account holder name matching
- Account status (active/dormant/closed)
- Branch code validation

---

## 10. Implementation Roadmap

### Phase 1: Foundation (Week 1-2)

| Task | Owner | Deliverable |
|------|-------|-------------|
| Database schema deployment | Engineering | PostgreSQL tables created |
| FICA verification API endpoints | Engineering | 4 endpoints deployed |
| LexisNexis integration contract | Legal/Procurement | Signed agreement |
| DPO appointment | HR/Legal | DPO designated |
| POPIA registration submitted | DPO | Registration reference |

### Phase 2: Core Compliance (Week 2-4)

| Task | Owner | Deliverable |
|------|-------|-------------|
| LexisNexis API integration | Engineering | PEP/sanctions screening live |
| Consent management system | Engineering | 3 endpoints deployed |
| Suspicious transaction monitoring | Engineering | 8 detection rules active |
| DSAR request handling | Engineering | DSAR endpoint + workflow |
| Privacy policy publication | Legal/DPO | Published on website |

### Phase 3: Reporting & Audit (Week 4-5)

| Task | Owner | Deliverable |
|------|-------|-------------|
| FIC goAML integration | Engineering | STR/CTR auto-filing |
| Daily reconciliation automation | Engineering | Scheduled pipeline |
| Audit trail integrity verification | Engineering | Quarterly verification job |
| DPIA completion | DPO | Signed DPIA document |
| Breach notification procedure | CISO/DPO | Documented + tested |

### Phase 4: Certification (Week 5-7)

| Task | Owner | Deliverable |
|------|-------|-------------|
| FICA compliance audit (internal) | Compliance Officer | Audit report |
| POPIA compliance audit (external) | External DPO consultant | Compliance certificate |
| SARB Circular 9 attestation | Compliance Officer | Signed attestation |
| FNB outsourcing agreement | Legal Counsel | Executed agreement |
| Board compliance resolution | Board | Signed resolution |

---

## 11. Appendix: Templates & Forms

### 11.1 Privacy Policy Template (Summary)

**Kore Collective (Pty) Ltd — Privacy Policy for FNB Banking Services**

We collect and process the following personal information for the purpose of facilitating payments via First National Bank (FNB) Corporate Banking:

- **Banking details:** Account number, branch code, account holder name
- **Identity information:** ID number (individuals), company registration (entities)
- **Transaction records:** Payment amounts, dates, references, UETR

**Legal basis:** POPIA Section 11(1)(a) — Consent; Section 11(1)(b) — Performance of contract

**Data sharing:** We share your information with:
- FNB Corporate Banking (payment processing)
- Financial Intelligence Centre (regulatory reporting, where required by law)
- LexisNexis (PEP/sanctions screening)

**Retention:** Transaction records are retained for 7 years per SARB requirements. Beneficiary records are retained for 5 years per FICA requirements.

**Your rights:** You have the right to access, rectify, and object to processing of your personal information. Contact: compliance@korecollective.co.za

### 11.2 Board Resolution Template

**RESOLUTION OF THE BOARD OF DIRECTORS OF KORE COLLECTIVE (PTY) LTD**

**Re: Approval of FNB Corporate Banking Integration — Regulatory Compliance**

RESOLVED THAT:

1. The Board has reviewed the FICA/POPIA Compliance Implementation Specification dated March 2026.
2. The Board approves the investment of R2,000,000 for compliance implementation.
3. The Board appoints [NAME] as Data Protection Officer (DPO).
4. The Board authorizes the CEO to execute the FNB outsourcing agreement.
5. The Board directs the Compliance Officer to obtain FICA compliance certification within 7 weeks.
6. The Board directs the DPO to complete POPIA registration within 3 weeks.

Signed: _________________________ Date: _____________  
Chairperson

---

**END OF SPECIFICATION**

**Next Steps:**
1. Present to CCO for initial review
2. Submit to external DPO consultant for POPIA review
3. Engage legal counsel for FNB outsourcing agreement
4. Begin Phase 1 database deployment immediately
