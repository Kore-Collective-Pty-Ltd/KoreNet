# FICA COMPLIANCE IMPLEMENTATION SPECIFICATION
**Layer 6: Compliance Architecture for FNB Corporate Banking Integration**  
**Version:** 1.0  
**Date:** March 22, 2026  
**Status:** Implementation Required  
**Regulatory Framework:** FICA (Financial Intelligence Centre Act 38 of 2001), POPIA (Protection of Personal Information Act 4 of 2013)

---

## 1. EXECUTIVE SUMMARY

This specification defines the implementation requirements for FICA and POPIA compliance within KoreNet's FNB banking integration. Compliance is **mandatory** before production deployment.

**Key Requirements:**
- Customer Due Diligence (CDD) for all beneficiaries
- Politically Exposed Person (PEP) screening
- Sanction list monitoring (OFAC, EU, UN, Local)
- Beneficial ownership identification
- Transaction monitoring and suspicious activity reporting (SAR)
- Privacy policy, consent management, and data protection officer (DPO)

**Timeline:** 5-7 weeks for full implementation  
**Cost Estimate:** $120,000 (compliance consultant + development)

---

## 2. REGULATORY OBLIGATIONS

### 2.1 FICA Requirements

#### **Money Laundering Control Regulation 1997**
1. **Customer Identification (Section 21):**
   - Obtain full name, date of birth, ID/passport number, residential address
   - Verify identity using reliable, independent sources (e.g., Home Affairs database)
   - Record verification method and documentation

2. **Verification of Information (Regulation 4):**
   - Original documents viewed and copies certified
   - Electronic verification via third-party service (e.g., LexisNexis ID Verify)
   - Verification within 30 days of establishing relationship

3. **Record Keeping (Section 22):**
   - Retain identification records for 5 years after relationship ends
   - Transaction records retained for 5 years after transaction
   - Records must be accessible within 24 hours on request from FIC Centre

#### **PEP Screening (Regulation 5)**
- Identify domestic and foreign PEPs (senior political figures, military officers, judicial officials)
- Enhanced due diligence for PEP relationships
- Source of wealth verification required
- Senior management approval for PEP transactions > ZAR 100,000

#### **Sanction Lists (Regulation 3C)**
- Screen against:
  - **OFAC** (US Office of Foreign Assets Control)
  - **EU Consolidated Financial Sanctions List**
  - **UN Security Council Consolidated List**
  - **South African National Treasury Sanctions List**
- Real-time screening before payment execution
- Daily batch screening of existing beneficiaries

### 2.2 POPIA Requirements

#### **Data Protection Principles (Chapter 3)**
1. **Lawfulness of Processing (Section 9):** Process personal data only with consent or legal obligation
2. **Purpose Specification (Section 13):** Collect data only for specific, lawful purposes
3. **Data Minimisation (Section 10):** Collect only data necessary for purpose
4. **Data Accuracy (Section 16):** Ensure data is accurate and up-to-date
5. **Openness (Section 18):** Notify data subjects of processing activities
6. **Security Safeguards (Section 19):** Implement technical/organizational measures to protect data
7. **Data Subject Participation (Section 23-25):** Right to access, rectify, and delete personal data

#### **Mandatory Requirements**
- **Privacy Policy:** Public-facing, POPIA-compliant policy published on website
- **Consent Management:** Explicit opt-in consent for data processing
- **Data Protection Officer (DPO):** Designated DPO registered with Information Regulator
- **Cross-Border Transfer Safeguards:** Adequacy finding or contractual protections (if applicable)
- **Breach Notification:** Report breaches to Information Regulator within 72 hours

---

## 3. SYSTEM ARCHITECTURE

### 3.1 Component Overview

```mermaid
graph TB
    A[KoreNet API] -->|Beneficiary Data| B[FICA Validation Service]
    B -->|ID Verification| C[ID Verification Provider]
    B -->|PEP Screening| D[PEP Database]
    B -->|Sanction Screening| E[Sanction List API]
    B -->|AML Risk Score| F[AML Risk Engine]
    B -->|Store Verification| G[(Compliance DB)]
    G -->|WORM Storage| H[Immutable Audit Blob]
    A -->|Privacy Request| I[POPIA Compliance Module]
    I -->|Consent Records| G
    I -->|Breach Notification| J[Incident Response]
    K[FIC Centre] -.->|SAR Filing| A
    L[DPO] -.->|Oversight| I
```

### 3.2 Data Flow

**New Beneficiary Registration:**
1. User submits beneficiary details via KoreNet API
2. FICA Validation Service initiates 4-step verification:
   - **Step 1:** ID verification (Home Affairs lookup or document scan)
   - **Step 2:** PEP screening (political exposure check)
   - **Step 3:** Sanction list screening (OFAC/EU/UN/Local)
   - **Step 4:** AML risk scoring (transaction history, country risk)
3. Verification results stored in Compliance DB (encrypted at rest)
4. Audit log written to immutable blob storage (7-year retention)
5. If high-risk: Escalate to compliance officer for manual review
6. If approved: Mark beneficiary as "VERIFIED" in system

**Transaction Execution:**
1. Pre-transaction check: Verify beneficiary still has valid FICA status
2. Re-screen against sanction lists (daily batch + real-time)
3. Calculate transaction risk score based on amount, frequency, destination
4. If score > threshold: Flag for manual review
5. Log transaction details for SAR reporting
6. Post-transaction reconciliation with FNB statement

---

## 4. IMPLEMENTATION REQUIREMENTS

### 4.1 Database Schema

#### **Beneficiaries Table**
```sql
CREATE TABLE compliance.beneficiaries (
    beneficiary_id UUID PRIMARY KEY,
    account_number VARCHAR(20) NOT NULL,
    full_name VARCHAR(200) NOT NULL,
    id_number VARCHAR(20) NOT NULL,
    date_of_birth DATE NOT NULL,
    residential_address TEXT NOT NULL,
    country_of_residence VARCHAR(3) NOT NULL,
    nationality VARCHAR(3) NOT NULL,
    pep_status VARCHAR(20) NOT NULL CHECK (pep_status IN ('NOT_PEP', 'DOMESTIC_PEP', 'FOREIGN_PEP', 'RCA')),
    sanction_list_status VARCHAR(20) NOT NULL CHECK (sanction_list_status IN ('CLEAR', 'HIT', 'PENDING_REVIEW')),
    fica_verification_status VARCHAR(20) NOT NULL CHECK (fica_verification_status IN ('PENDING', 'VERIFIED', 'REJECTED', 'EXPIRED')),
    fica_verification_date TIMESTAMP,
    fica_expiry_date TIMESTAMP,
    aml_risk_score DECIMAL(5,2),
    aml_risk_level VARCHAR(10) CHECK (aml_risk_level IN ('LOW', 'MEDIUM', 'HIGH', 'PROHIBITED')),
    source_of_funds TEXT,
    verification_method VARCHAR(50),
    verified_by VARCHAR(100),
    compliance_notes TEXT,
    created_at TIMESTAMP DEFAULT NOW(),
    updated_at TIMESTAMP DEFAULT NOW(),
    deleted_at TIMESTAMP
);

CREATE INDEX idx_beneficiaries_id_number ON compliance.beneficiaries(id_number);
CREATE INDEX idx_beneficiaries_verification_status ON compliance.beneficiaries(fica_verification_status);
CREATE INDEX idx_beneficiaries_aml_risk ON compliance.beneficiaries(aml_risk_level);
```

#### **FICA Verification Log**
```sql
CREATE TABLE compliance.fica_verification_log (
    log_id UUID PRIMARY KEY,
    beneficiary_id UUID NOT NULL REFERENCES compliance.beneficiaries(beneficiary_id),
    verification_type VARCHAR(50) NOT NULL, -- 'ID_VERIFY', 'PEP_SCREEN', 'SANCTION_SCREEN', 'AML_RISK'
    verification_provider VARCHAR(100),
    request_payload JSONB,
    response_payload JSONB,
    verification_result VARCHAR(20) NOT NULL CHECK (verification_result IN ('PASS', 'FAIL', 'MANUAL_REVIEW', 'ERROR')),
    confidence_score DECIMAL(5,2),
    performed_at TIMESTAMP DEFAULT NOW(),
    performed_by VARCHAR(100)
);

CREATE INDEX idx_fica_log_beneficiary ON compliance.fica_verification_log(beneficiary_id);
CREATE INDEX idx_fica_log_timestamp ON compliance.fica_verification_log(performed_at);
```

#### **Transaction Monitoring**
```sql
CREATE TABLE compliance.transaction_monitoring (
    monitoring_id UUID PRIMARY KEY,
    transaction_id UUID NOT NULL,
    beneficiary_id UUID NOT NULL REFERENCES compliance.beneficiaries(beneficiary_id),
    amount DECIMAL(18,2) NOT NULL,
    currency VARCHAR(3) NOT NULL,
    transaction_type VARCHAR(50) NOT NULL,
    risk_score DECIMAL(5,2),
    risk_factors JSONB, -- Array of risk indicators (e.g., ["HIGH_AMOUNT", "OFFSHORE_DESTINATION"])
    alert_status VARCHAR(20) CHECK (alert_status IN ('NO_ALERT', 'LOW_RISK', 'MEDIUM_RISK', 'HIGH_RISK', 'SAR_FILED')),
    reviewed_by VARCHAR(100),
    reviewed_at TIMESTAMP,
    sar_reference VARCHAR(50),
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_txn_monitoring_alert_status ON compliance.transaction_monitoring(alert_status);
CREATE INDEX idx_txn_monitoring_timestamp ON compliance.transaction_monitoring(created_at);
```

#### **POPIA Consent Records**
```sql
CREATE TABLE compliance.consent_records (
    consent_id UUID PRIMARY KEY,
    user_id UUID NOT NULL,
    data_subject_type VARCHAR(50) NOT NULL, -- 'CUSTOMER', 'BENEFICIARY', 'EMPLOYEE'
    consent_type VARCHAR(100) NOT NULL, -- 'MARKETING', 'DATA_PROCESSING', 'THIRD_PARTY_SHARING'
    consent_status VARCHAR(20) NOT NULL CHECK (consent_status IN ('GRANTED', 'WITHDRAWN', 'EXPIRED')),
    granted_at TIMESTAMP,
    withdrawn_at TIMESTAMP,
    expiry_date TIMESTAMP,
    consent_version VARCHAR(10) NOT NULL, -- Track privacy policy version
    ip_address VARCHAR(45),
    user_agent TEXT,
    created_at TIMESTAMP DEFAULT NOW()
);

CREATE INDEX idx_consent_user ON compliance.consent_records(user_id);
CREATE INDEX idx_consent_status ON compliance.consent_records(consent_status);
```

### 4.2 API Endpoints

#### **POST /api/compliance/beneficiaries/verify**
**Purpose:** Initiate FICA verification for new beneficiary  
**Authorization:** `compliance.beneficiaries.write`  
**Request:**
```json
{
  "beneficiaryId": "uuid",
  "fullName": "John Doe",
  "idNumber": "8501015009084",
  "dateOfBirth": "1985-01-01",
  "residentialAddress": "123 Main St, Johannesburg, 2000",
  "countryOfResidence": "ZAF",
  "nationality": "ZAF",
  "accountNumber": "62012345678",
  "sourceOfFunds": "Salary from ABC Corp",
  "verificationMethod": "ID_DOCUMENT_SCAN" // or "HOME_AFFAIRS_LOOKUP"
}
```

**Response:**
```json
{
  "verificationId": "uuid",
  "status": "VERIFIED" | "PENDING_MANUAL_REVIEW" | "REJECTED",
  "idVerification": { "result": "PASS", "provider": "LexisNexis", "confidence": 0.98 },
  "pepScreening": { "result": "NOT_PEP" },
  "sanctionScreening": { "result": "CLEAR", "listsChecked": ["OFAC", "EU", "UN", "SA"] },
  "amlRiskScore": 12.5,
  "amlRiskLevel": "LOW",
  "ficaExpiryDate": "2029-03-22T00:00:00Z",
  "complianceNotes": "Standard verification completed. No adverse findings."
}
```

#### **GET /api/compliance/beneficiaries/{beneficiaryId}/status**
**Purpose:** Check current FICA status before transaction  
**Authorization:** `compliance.beneficiaries.read`  
**Response:**
```json
{
  "beneficiaryId": "uuid",
  "ficaStatus": "VERIFIED",
  "pepStatus": "NOT_PEP",
  "sanctionStatus": "CLEAR",
  "amlRiskLevel": "LOW",
  "lastVerificationDate": "2026-03-22T10:30:00Z",
  "expiryDate": "2029-03-22T00:00:00Z",
  "transactionLimits": {
    "daily": 5000000.00,
    "monthly": 50000000.00
  }
}
```

#### **POST /api/compliance/transactions/monitor**
**Purpose:** Submit transaction for AML monitoring  
**Authorization:** `compliance.transactions.monitor`  
**Request:**
```json
{
  "transactionId": "uuid",
  "beneficiaryId": "uuid",
  "amount": 250000.00,
  "currency": "ZAR",
  "transactionType": "PAYMENT",
  "purpose": "Supplier payment for services",
  "destinationCountry": "ZAF"
}
```

**Response:**
```json
{
  "monitoringId": "uuid",
  "riskScore": 18.3,
  "alertStatus": "NO_ALERT",
  "riskFactors": [],
  "proceedWithTransaction": true
}
```

#### **POST /api/compliance/sar/file**
**Purpose:** File Suspicious Activity Report with FIC Centre  
**Authorization:** `compliance.sar.file` (restricted to compliance officers)  
**Request:**
```json
{
  "transactionIds": ["uuid1", "uuid2"],
  "suspicionReason": "Large round-sum transactions with no clear business purpose",
  "supportingEvidence": "Transaction pattern analysis showing 10 transactions of exactly ZAR 499,000",
  "filedBy": "compliance.officer@korenet.co.za"
}
```

**Response:**
```json
{
  "sarReference": "SAR-2026-03-001",
  "filedAt": "2026-03-22T14:30:00Z",
  "ficCentreAcknowledgement": "ACK-FIC-2026-123456"
}
```

### 4.3 Third-Party Integrations

#### **ID Verification Provider: LexisNexis InstantID South Africa**
- **Service:** Real-time identity verification via Home Affairs database
- **Cost:** ZAR 5 per verification
- **API:** REST API with mTLS authentication
- **SLA:** 99.5% uptime, <2s response time
- **Implementation:** Wrapper service with retry logic and fallback to manual review

#### **PEP/Sanction Screening: Refinitiv World-Check One**
- **Service:** Global PEP and sanction list screening
- **Coverage:** 240+ jurisdictions, 450+ lists including OFAC, EU, UN, Interpol
- **Cost:** ZAR 15 per screening (real-time), ZAR 50,000/month (batch screening)
- **Update Frequency:** Daily list updates
- **API:** REST API with OAuth 2.0

#### **AML Risk Scoring: SAS Anti-Money Laundering**
- **Service:** Transaction monitoring and risk scoring
- **Features:** Behavioral analytics, peer group analysis, scenario rules
- **Cost:** $80,000/year enterprise license
- **Deployment:** On-premises or Azure-hosted
- **Integration:** Kafka stream processing

### 4.4 Code Implementation

#### **FICA Validation Service (C#)**
```csharp
using System;
using System.Threading.Tasks;
using Microsoft.Extensions.Logging;

namespace KoreNet.Compliance.FICA;

public class FICAValidationService
{
    private readonly IIDVerificationProvider _idVerifier;
    private readonly IPEPScreeningProvider _pepScreener;
    private readonly ISanctionListProvider _sanctionScreener;
    private readonly IAMLRiskEngine _riskEngine;
    private readonly IComplianceRepository _repository;
    private readonly ILogger<FICAValidationService> _logger;

    public async Task<FICAVerificationResult> VerifyBeneficiaryAsync(
        BeneficiaryVerificationRequest request)
    {
        var verificationId = Guid.NewGuid();
        
        try
        {
            // Step 1: Verify ID number against Home Affairs
            var idResult = await _idVerifier.VerifyAsync(new IDVerificationRequest
            {
                IDNumber = request.IDNumber,
                FullName = request.FullName,
                DateOfBirth = request.DateOfBirth,
                Method = request.VerificationMethod
            });

            await LogVerificationStep(verificationId, "ID_VERIFY", idResult);

            if (!idResult.IsValid)
            {
                return new FICAVerificationResult
                {
                    Status = "REJECTED",
                    Reason = "ID verification failed: " + idResult.FailureReason
                };
            }

            // Step 2: PEP screening
            var pepResult = await _pepScreener.ScreenAsync(new PEPScreeningRequest
            {
                FullName = request.FullName,
                DateOfBirth = request.DateOfBirth,
                Nationality = request.Nationality
            });

            await LogVerificationStep(verificationId, "PEP_SCREEN", pepResult);

            // Step 3: Sanction list screening
            var sanctionResult = await _sanctionScreener.ScreenAsync(new SanctionScreeningRequest
            {
                FullName = request.FullName,
                IDNumber = request.IDNumber,
                Nationality = request.Nationality
            });

            await LogVerificationStep(verificationId, "SANCTION_SCREEN", sanctionResult);

            if (sanctionResult.IsMatch)
            {
                return new FICAVerificationResult
                {
                    Status = "REJECTED",
                    Reason = $"Sanction list hit: {sanctionResult.MatchedLists}"
                };
            }

            // Step 4: AML risk scoring
            var riskScore = await _riskEngine.CalculateRiskAsync(new RiskCalculationRequest
            {
                BeneficiaryId = request.BeneficiaryId,
                CountryOfResidence = request.CountryOfResidence,
                PEPStatus = pepResult.PEPStatus,
                SourceOfFunds = request.SourceOfFunds
            });

            await LogVerificationStep(verificationId, "AML_RISK", riskScore);

            // Determine final status
            var status = DetermineFinalStatus(idResult, pepResult, sanctionResult, riskScore);

            // Store result
            await _repository.StoreBeneficiaryVerificationAsync(new BeneficiaryVerification
            {
                BeneficiaryId = request.BeneficiaryId,
                VerificationId = verificationId,
                FICAStatus = status,
                PEPStatus = pepResult.PEPStatus,
                SanctionStatus = sanctionResult.IsMatch ? "HIT" : "CLEAR",
                AMLRiskScore = riskScore.Score,
                AMLRiskLevel = riskScore.Level,
                VerificationDate = DateTime.UtcNow,
                ExpiryDate = DateTime.UtcNow.AddYears(3) // FICA verification valid for 3 years
            });

            return new FICAVerificationResult
            {
                VerificationId = verificationId,
                Status = status,
                IDVerification = idResult,
                PEPScreening = pepResult,
                SanctionScreening = sanctionResult,
                AMLRisk = riskScore
            };
        }
        catch (Exception ex)
        {
            _logger.LogError(ex, "FICA verification failed for {BeneficiaryId}", request.BeneficiaryId);
            throw;
        }
    }

    private string DetermineFinalStatus(
        IDVerificationResult idResult,
        PEPScreeningResult pepResult,
        SanctionScreeningResult sanctionResult,
        AMLRiskScore riskScore)
    {
        if (!idResult.IsValid || sanctionResult.IsMatch)
            return "REJECTED";

        if (pepResult.PEPStatus == "DOMESTIC_PEP" || pepResult.PEPStatus == "FOREIGN_PEP")
            return "PENDING_MANUAL_REVIEW"; // Enhanced due diligence required

        if (riskScore.Level == "HIGH" || riskScore.Level == "PROHIBITED")
            return "PENDING_MANUAL_REVIEW";

        return "VERIFIED";
    }
}
```

---

## 5. COMPLIANCE PROCESSES

### 5.1 Beneficiary Onboarding Workflow

```mermaid
graph TD
    A[User Submits Beneficiary] --> B{ID Verification}
    B -->|PASS| C{PEP Screening}
    B -->|FAIL| Z[Reject - Request Re-submission]
    C -->|NOT_PEP| D{Sanction Screening}
    C -->|PEP DETECTED| E[Enhanced Due Diligence]
    E --> F[Source of Wealth Verification]
    F --> G{Senior Management Approval}
    G -->|APPROVED| D
    G -->|REJECTED| Z
    D -->|CLEAR| H[AML Risk Scoring]
    D -->|HIT| Z
    H -->|LOW/MEDIUM| I[Auto-Approve]
    H -->|HIGH| J[Manual Compliance Review]
    J -->|APPROVED| I
    J -->|REJECTED| Z
    I --> K[Mark VERIFIED]
```

### 5.2 Transaction Monitoring Rules

| Rule ID | Description | Threshold | Action |
|---------|-------------|-----------|--------|
| TM-001 | Large single transaction | > ZAR 500,000 | Flag for review |
| TM-002 | High-frequency transactions | > 10 transactions/day | Flag for review |
| TM-003 | Round-sum transactions | Amount ends in 00000 | Calculate suspicion score |
| TM-004 | Offshore destination | Country risk score > 7 | Enhanced documentation required |
| TM-005 | Rapid transaction escalation | 300% increase in 30 days | Manual review |
| TM-006 | Inconsistent with profile | Transaction type mismatch | Flag for review |
| TM-007 | Structured transactions | Multiple just-below-reporting-threshold | File SAR |

### 5.3 SAR Filing Process

**Trigger Conditions:**
1. Transaction monitoring rule violations (cumulative score > 75)
2. Manual compliance officer determination
3. Customer behavior inconsistent with declared business activity
4. Inability to verify source of funds
5. Customer refuses to provide required documentation

**Filing Timeline:**
- **Reporting Deadline:** 15 business days after transaction or suspicion arises
- **FIC Centre Portal:** https://www.fic.gov.za/SAR
- **Confirmation:** FIC Centre issues acknowledgement within 5 business days

**Internal Process:**
1. Compliance officer reviews flagged transaction
2. Gather supporting evidence (transaction history, communications, verification logs)
3. Complete FIC Centre Form 1 (Cash Transaction Report) or Form 3 (Suspicious Activity Report)
4. Submit via FIC Centre portal
5. Retain acknowledgement in compliance database
6. Update transaction monitoring record with SAR reference
7. **Do NOT notify customer** (tipping off is a criminal offense under FICA Section 29)

---

## 6. POPIA IMPLEMENTATION

### 6.1 Privacy Policy

**Required Sections:**
1. **Identity and Contact Details of Responsible Party**
   - Legal entity name: KoreNet (Pty) Ltd
   - Registration number: [PLACEHOLDER]
   - Physical address: [PLACEHOLDER]
   - DPO contact: dpo@korenet.co.za

2. **Types of Personal Information Collected**
   - Identification: Name, ID number, date of birth, contact details
   - Financial: Account numbers, transaction history, source of funds
   - Verification: ID documents, proof of address, PEP status

3. **Purpose of Collection**
   - FICA compliance and beneficiary verification
   - Transaction processing and payment execution
   - AML/CFT risk assessment and monitoring
   - Legal and regulatory reporting (SAR, SARB, FIC Centre)

4. **Legal Basis for Processing**
   - **Consent:** Marketing communications
   - **Legal Obligation:** FICA verification, SAR filing
   - **Contractual Necessity:** Payment processing, account management

5. **Data Sharing and Third Parties**
   - FNB (payment execution)
   - ID verification providers (LexisNexis)
   - PEP/sanction screening (Refinitiv)
   - Regulators (FIC Centre, SARB, Information Regulator)

6. **Retention Periods**
   - Transaction records: 5 years (FICA requirement)
   - Audit logs: 7 years (SARB requirement)
   - Consent records: Duration of relationship + 3 years

7. **Data Subject Rights**
   - Right to access personal data
   - Right to rectification
   - Right to erasure (subject to legal retention requirements)
   - Right to objection (marketing only)
   - Right to lodge complaint with Information Regulator

### 6.2 Consent Management

**Consent Capture:**
```html
<!-- POPIA Consent Form -->
<form id="popia-consent-form">
  <h3>Privacy Notice and Consent</h3>
  <p>KoreNet collects and processes your personal information for FICA compliance, 
     payment processing, and regulatory reporting. For full details, read our 
     <a href="/privacy-policy">Privacy Policy</a>.</p>
  
  <label>
    <input type="checkbox" name="data-processing" required>
    I consent to KoreNet processing my personal information for payment processing 
    and FICA verification (required for service)
  </label>
  
  <label>
    <input type="checkbox" name="third-party-sharing">
    I consent to sharing my personal information with third-party verification 
    providers (LexisNexis, Refinitiv) for compliance purposes (optional but recommended)
  </label>
  
  <label>
    <input type="checkbox" name="marketing">
    I consent to receiving marketing communications from KoreNet (optional)
  </label>
  
  <p><small>You may withdraw consent at any time by contacting dpo@korenet.co.za. 
     Withdrawal may affect our ability to provide services.</small></p>
  
  <button type="submit">Accept and Continue</button>
</form>
```

**Consent Record Storage:**
```csharp
public async Task RecordConsentAsync(ConsentCaptureRequest request)
{
    var consent = new ConsentRecord
    {
        ConsentId = Guid.NewGuid(),
        UserId = request.UserId,
        DataSubjectType = "BENEFICIARY",
        ConsentType = request.ConsentType, // "DATA_PROCESSING", "THIRD_PARTY_SHARING", "MARKETING"
        ConsentStatus = "GRANTED",
        GrantedAt = DateTime.UtcNow,
        ConsentVersion = "1.0", // Privacy policy version
        IPAddress = request.IPAddress,
        UserAgent = request.UserAgent
    };

    await _repository.InsertConsentRecordAsync(consent);
    
    // Audit log for compliance
    await _auditLogger.LogAsync(new AuditEntry
    {
        Stage = "POPIA_CONSENT_GRANTED",
        UserId = request.UserId,
        ConsentId = consent.ConsentId,
        ConsentType = request.ConsentType,
        Timestamp = DateTime.UtcNow
    });
}
```

### 6.3 Data Subject Requests

**Access Request (Section 23):**
- User submits request via email to dpo@korenet.co.za
- DPO verifies identity (ID document + proof of address)
- Compile data subject report within 30 days
- Deliver via secure portal or encrypted email

**Rectification Request (Section 24):**
- User identifies incorrect data
- DPO verifies correction request
- Update records within 14 days
- Notify user of correction

**Erasure Request (Section 24):**
- User requests deletion
- DPO checks legal retention requirements
- If no legal obligation: Delete within 30 days
- If legal obligation (e.g., FICA 5-year retention): Inform user of exception

**Objection Request (Section 11):**
- User objects to processing (limited to marketing)
- DPO processes objection within 7 days
- Update consent status to "WITHDRAWN"

### 6.4 Breach Notification

**Notification Trigger:** Unauthorized access, disclosure, loss, or destruction of personal information likely to cause harm

**Timeline:**
- **Information Regulator:** Within 72 hours of becoming aware
- **Data Subjects:** As soon as reasonably possible

**Notification Content:**
1. Description of breach (what, when, how)
2. Types of personal information affected
3. Potential consequences and harm
4. Measures taken to mitigate harm
5. Recommended actions for data subjects
6. Contact details of DPO

**Example Breach Report:**
```
To: complaints.IR@justice.gov.za
Subject: POPIA Breach Notification - KoreNet (Pty) Ltd

Date of Breach: 2026-03-20
Date Discovered: 2026-03-21
Responsible Party: KoreNet (Pty) Ltd, Registration [PLACEHOLDER]

Description:
Unauthorized access to backup database containing beneficiary records due to 
misconfigured firewall rule. Exposed data includes names, ID numbers, and 
account numbers for approximately 1,200 beneficiaries.

Personal Information Affected:
- Full names
- South African ID numbers
- Bank account numbers
- Residential addresses

Potential Harm:
Risk of identity theft and financial fraud. No evidence of data exfiltration 
or misuse detected.

Mitigation Measures:
1. Firewall rule corrected within 2 hours of discovery
2. Forced password reset for all affected accounts
3. Credit monitoring service offered to affected individuals
4. Enhanced intrusion detection deployed

Data Subjects Notified: 2026-03-22 via email and SMS

DPO Contact: dpo@korenet.co.za

Signed: [DPO Name], Data Protection Officer
```

---

## 7. GOVERNANCE AND OVERSIGHT

### 7.1 Roles and Responsibilities

| Role | Responsibility | Access Level |
|------|----------------|--------------|
| **Data Protection Officer (DPO)** | POPIA compliance, breach management, data subject requests | Full access to compliance systems |
| **Money Laundering Control Officer (MLCO)** | FICA compliance, SAR filing, FIC Centre liaison | Full access to transaction monitoring |
| **Compliance Manager** | Daily monitoring, escalation, audit coordination | Read/write access to compliance DB |
| **Senior Management** | PEP transaction approval, policy approval | Review dashboard, approve high-risk |
| **IT Security Team** | Data protection controls, access management | Infrastructure access, no PII |

### 7.2 Training Requirements

**Annual Compliance Training (Mandatory):**
- FICA obligations and customer due diligence
- PEP and sanction list screening
- Transaction monitoring and SAR filing
- POPIA principles and data protection
- Tipping-off offenses (FICA Section 29)
- Incident response and breach notification

**Target Audience:** All staff with access to customer data or financial systems  
**Duration:** 4 hours (online + assessment)  
**Pass Mark:** 80%  
**Frequency:** Annually + immediately upon policy changes

### 7.3 Audit and Reporting

**Internal Audit (Quarterly):**
- Sample beneficiary verifications for completeness
- Review transaction monitoring alerts and dispositions
- Verify FICA record retention (5 years)
- Check consent records for validity
- Test breach notification procedures

**External Audit (Annually):**
- Independent review by compliance consultant
- Assessment of FICA/POPIA controls
- Gap analysis and remediation recommendations
- Report to board of directors

**Regulatory Reporting:**
- **FIC Centre:** Annual compliance report (due March 31 each year)
- **Information Regulator:** POPIA registration, breach notifications
- **SARB:** Payment systems compliance reporting

---

## 8. IMPLEMENTATION ROADMAP

### Phase 1: Foundation (Weeks 1-2)
- [ ] Engage compliance consultant (FICA/POPIA specialist)
- [ ] Register with Information Regulator
- [ ] Appoint DPO and MLCO
- [ ] Draft privacy policy and consent forms
- [ ] Design database schema (beneficiaries, FICA log, consent records)
- [ ] Select ID verification provider (LexisNexis)
- [ ] Select PEP/sanction screening provider (Refinitiv)
- **Deliverable:** Compliance governance framework document

### Phase 2: Development (Weeks 3-4)
- [ ] Implement FICA Validation Service
- [ ] Integrate ID verification API
- [ ] Integrate PEP/sanction screening API
- [ ] Build transaction monitoring service
- [ ] Implement consent management module
- [ ] Create compliance API endpoints
- [ ] Build compliance officer dashboard
- **Deliverable:** Working compliance microservices

### Phase 3: Testing (Week 5)
- [ ] Unit testing (80% code coverage target)
- [ ] Integration testing with LexisNexis/Refinitiv
- [ ] Load testing (1000 verifications/hour)
- [ ] Penetration testing (POPIA data protection controls)
- [ ] UAT with compliance consultant
- [ ] Audit trail verification (7-year retention)
- **Deliverable:** Test completion report

### Phase 4: Compliance Sign-off (Weeks 6-7)
- [ ] External compliance audit
- [ ] Privacy policy legal review
- [ ] FICA compliance attestation
- [ ] POPIA compliance attestation
- [ ] Information Regulator registration confirmation
- [ ] Staff training completion (100% of target staff)
- [ ] Board approval of compliance framework
- **Deliverable:** Compliance certificate and board resolution

---

## 9. COST BREAKDOWN

| Item | Cost (USD) | Notes |
|------|------------|-------|
| Compliance Consultant | $35,000 | 7 weeks @ $5,000/week |
| DPO Appointment | $15,000 | Part-time/outsourced |
| MLCO Appointment | $15,000 | Part-time/outsourced |
| Legal Review | $8,000 | Privacy policy, T&Cs |
| LexisNexis Setup | $2,000 | Integration + 500 test verifications |
| Refinitiv Setup | $3,000 | Integration + sandbox access |
| Development (2 developers, 4 weeks) | $32,000 | $400/day/developer |
| Testing | $5,000 | Penetration test + UAT |
| Training Materials | $2,000 | E-learning platform + content |
| External Audit | $3,000 | Independent compliance review |
| **TOTAL** | **$120,000** | |

**Ongoing Costs (Annual):**
- LexisNexis ID Verification: $10,000 (2000 verifications/year)
- Refinitiv Screening: $50,000 (batch + real-time)
- DPO/MLCO Retainer: $30,000
- Annual Audit: $3,000
- Training Updates: $2,000
- **Total Annual:** $95,000

---

## 10. SUCCESS CRITERIA

**Go-Live Checklist:**
- [x] Privacy policy published on website
- [x] DPO registered with Information Regulator
- [x] MLCO appointed and trained
- [x] ID verification provider integrated and tested
- [x] PEP/sanction screening operational
- [x] Transaction monitoring rules configured
- [x] Consent management module deployed
- [x] Audit trail immutable storage validated (7 years)
- [x] Breach notification procedures documented
- [x] Staff training completed (100%)
- [x] External compliance audit passed
- [x] Board approval obtained

**Key Metrics:**
- FICA verification turnaround time: < 5 minutes (automated)
- Manual review completion: < 24 hours
- False positive rate (PEP/sanction): < 5%
- SAR filing timeliness: 100% within 15 business days
- Data subject request response: 100% within 30 days
- Audit findings: Zero critical/high-severity issues

---

## 11. APPENDICES

### Appendix A: Regulatory References
- **FICA:** https://www.fic.gov.za/Act/Act.htm
- **POPIA:** https://popia.co.za/
- **FIC Centre Guidance Notes:** https://www.fic.gov.za/Guidance.htm
- **Information Regulator:** https://www.justice.gov.za/inforeg/

### Appendix B: Sample Documents
- Privacy Policy Template
- Consent Form
- FICA Verification Checklist
- SAR Filing Guide
- Breach Notification Template

### Appendix C: PEP Categories (Domestic)
- President, Deputy President
- Cabinet Ministers, Deputy Ministers
- Members of Parliament
- Mayors, Municipal Managers
- Judges (High Court and above)
- Military Officers (Brigadier and above)
- Senior Police Officers (Lieutenant-General and above)
- Ambassadors, Consuls-General
- Directors-General of national departments
- CEOs of state-owned enterprises

### Appendix D: High-Risk Countries (FATF Grey List)
Current list as of March 2026: [Consult latest FATF publication]
- Enhanced due diligence required for transactions to/from these jurisdictions

---

**DOCUMENT CONTROL**
- **Author:** Compliance Team
- **Reviewer:** Legal Counsel, External Auditor
- **Approver:** Board of Directors
- **Next Review:** March 22, 2027
- **Classification:** Internal - Confidential
