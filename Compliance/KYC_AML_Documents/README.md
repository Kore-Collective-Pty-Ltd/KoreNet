# KoreNet KYC/AML Compliance System

## Overview

The KoreNet KYC/AML Compliance System provides comprehensive Know Your Customer (KYC) and Anti-Money Laundering (AML) verification services for Kore Collective Pty Ltd and its financial operations. This system integrates Corporate Information Sheet (CIS) data, identity verification, biometric authentication, and regulatory compliance into the KoreNet platform.

## System Components

### 1. Corporate Information Sheet (CIS)

The CIS contains verified corporate information for Kore Collective Pty Ltd:

- **Corporation Name**: Kore Collective Pty Ltd
- **Registration Number**: 2020/118214/07
- **Date of Incorporation**: 09 March 2020
- **Jurisdiction**: Johannesburg/Gauteng/South Africa
- **Registered Address**: 70 Kruger Street, President Park AH, Midrand, Gauteng, 1685, South Africa

#### Board of Directors

- **Bryan Wayne Maiden** - Chief Executive Officer
  - ID: 7506255091083
  - Passport: A10475783 (Valid: 21 Apr 2023 - 20 Apr 2033)
  - Citizenship: South Africa
  
- **Francis Hendrika van Heerden** - Chief Operating Officer
- **Brett Aiden Riley** - Chief Risk Officer
- **David Andrew Ford** - Chief Compliance Officer

#### Non-Executive Directors

- **Zaheer Sheikh** - Chief Financial Officer
- **Thabiso Morrison Mokoena** - Chief Security Officer
- **Elise Tshilumbas** - Kore DRC, Mozambiques
- **Jethro Rombwa** - KORE Zimbabwe, Uganda, Zambia

### 2. Banking Information

**Appointed Paymaster**: KoreNet
- **Bank Address**: UAE
- **SWIFT Code**: Emirates-USD-Vault
- **Account Name**: Kore Collective
- **Local Bank ID**: EMIRATES_USD_1758221591

### 3. Document Categories

The system organizes KYC/AML documents into the following categories:

#### CIS Documents
- Corporate Information Sheet (DOCX format)
- Certificate of Incorporation
- Company Registration Documents

#### Proof of Address
- Lease Agreements (169 Trichardts - Lease.pdf)
- Utility Bills
- Bank Statements

#### Proof of Identity
- Passport Copies (bryan id.pdf)
- National ID Documents
- Driver's Licenses
- Photographs (francis_van_heerden_photo.jpg)

#### Corporate Documents
- Disclosure Documents (kore Collective DISCLOSURE.jpg)
- Board Resolutions
- Shareholder Agreements
- Tax Certificates

#### Biometric Data
- Fingerprints
- Facial Recognition Data
- Iris Scans
- Voice Prints

## API Endpoints

### CIS Verification Endpoints

All endpoints require JWT authentication via `Authorization: Bearer <token>` header.

#### 1. Verify KYC
```
GET /api/cis/verify-kyc/{entityId}
```

Verifies KYC compliance for a given entity (registration number or passport number).

**Response**:
```json
{
  "success": true,
  "verificationStatus": "VERIFIED",
  "verificationDate": "2025-10-30T14:30:00Z",
  "verificationOfficer": "KoreNet Compliance System",
  "verificationNotes": [
    "Corporate Information Sheet validated",
    "Registration Number: 2020/118214/07",
    "Date of Incorporation: 2020-03-09"
  ],
  "cisData": {
    "corporationName": "Kore Collective Pty Ltd",
    "registrationNumber": "2020/118214/07",
    "jurisdiction": "Johannesburg/Gauteng/South Africa"
  }
}
```

#### 2. AML Screening
```
GET /api/cis/aml-screening/{entityId}
```

Performs AML screening including sanctions list checks, PEP screening, and adverse media searches.

**Response**:
```json
{
  "success": true,
  "screeningStatus": "CLEARED",
  "riskLevel": "LOW",
  "flags": [
    "No adverse media found",
    "No PEP matches",
    "No sanctions list matches",
    "SARB compliant entity",
    "FIC registered and compliant"
  ],
  "sanctions": []
}
```

#### 3. Validate Corporate Information
```
GET /api/cis/validate/{registrationNumber}
```

Validates corporate registration information.

**Response**:
```json
{
  "success": true,
  "registrationNumber": "2020/118214/07",
  "isValid": true,
  "validatedAt": "2025-10-30T14:30:00Z",
  "message": "Corporate information validated successfully"
}
```

#### 4. Get CIS Data
```
GET /api/cis/data/{registrationNumber}
```

Retrieves complete CIS data for a registered entity.

**Response**: Complete CIS data including officers, addresses, and banking information.

#### 5. Generate CIS Certificate
```
GET /api/cis/certificate/{registrationNumber}
```

Generates a comprehensive KYC/AML compliance certificate.

**Response**:
```json
{
  "success": true,
  "registrationNumber": "2020/118214/07",
  "certificate": "═══════════════════════════════════════\n...",
  "generatedAt": "2025-10-30T14:30:00Z",
  "certificateId": "CIS-2020-118214-07-20251030143000"
}
```

#### 6. Comprehensive Verification
```
POST /api/cis/comprehensive-verification
Content-Type: application/json

{
  "entityId": "2020/118214/07"
}
```

Performs complete KYC verification, AML screening, and generates compliance certificate.

**Response**: Combined results from KYC, AML, and certificate generation.

## Database Schema

### CIS Records Table (`cis_records`)

Stores corporate information for verified entities.

**Columns**:
- `registration_number` (PK) - Company registration number
- `corporation_name` - Legal entity name
- `date_of_incorporation` - Incorporation date
- `incorporated_city`, `incorporated_state`, `incorporated_country` - Jurisdiction
- `registered_address`, `mailing_address` - Physical addresses
- `bank_name`, `bank_address`, `swift_code`, `account_name`, `local_bank_id` - Banking details
- `kyc_verified`, `aml_cleared`, `risk_level` - Compliance status
- `last_verification_date`, `verification_officer` - Verification tracking

### CIS Officers Table (`cis_officers`)

Stores information about corporate officers and directors.

**Columns**:
- `id` (PK) - Unique identifier
- `registration_number` (FK) - Links to CIS record
- `first_name`, `middle_name`, `last_name` - Officer name
- `title` - Position/role
- `officer_type` - Board/Non-Executive/Executive
- `passport_number`, `social_security_number` - Identity documents
- `date_of_birth`, `country_of_citizenship` - Personal information
- `home_address` - Residential address

### CIS Documents Table (`cis_documents`)

Tracks all uploaded KYC/AML documents.

**Columns**:
- `id` (PK) - Unique identifier
- `registration_number` (FK) - Links to CIS record
- `document_type` - Type of document (Passport, Lease, etc.)
- `document_path` - File system path
- `document_category` - Category (ProofOfAddress, ProofOfIdentity, etc.)
- `verified`, `verification_date`, `verified_by` - Verification status

### CIS Biometrics Table (`cis_biometrics`)

Stores biometric data for identity verification.

**Columns**:
- `id` (PK) - Unique identifier
- `registration_number` (FK) - Links to CIS record
- `passport_number`, `social_security_number` - Identity links
- `biometric_type` - Type (Fingerprint, Facial, Iris, Voice)
- `biometric_data` - Binary biometric data
- `biometric_hash` - Hash for verification
- `capture_method`, `capture_date`, `captured_by` - Capture metadata
- `verified`, `verification_score`, `verification_status` - Verification results
- `expiry_date`, `active` - Validity tracking

## Services

### CISVerificationService

Located in `Common.Fabric/Services/CISVerificationService.cs`

**Methods**:
- `VerifyKYCAsync(entityId)` - Verify KYC compliance
- `PerformAMLScreeningAsync(entityId)` - Perform AML screening
- `ValidateCorporateInformationAsync(registrationNumber)` - Validate corporate info
- `GetCISDataAsync(registrationNumber)` - Retrieve CIS data
- `ValidateOfficerAsync(passportNumber, socialSecurityNumber)` - Validate officer identity
- `GenerateCISCertificateAsync(registrationNumber)` - Generate compliance certificate

### RegulatoryComplianceService

Located in `Common.Fabric/Compliance/RegulatoryComplianceService.cs`

Integrates CIS verification with broader regulatory compliance framework including:
- SARB compliance validation
- FIC compliance checks
- Cross-border authorization
- Large value payment approvals
- Treasury PID code validation

## Compliance Standards

### Regulatory Frameworks

- **SARB** (South African Reserve Bank) - Weekly transfer limits, large value approvals
- **FIC** (Financial Intelligence Centre) - AML/CFT compliance
- **FATF** (Financial Action Task Force) - International AML standards
- **Basel III/IV** - Banking regulatory framework

### Verification Levels

1. **Basic KYC** - Corporate registration, officers, addresses
2. **Enhanced KYC** - Document verification, biometric authentication
3. **AML Screening** - Sanctions lists, PEP screening, adverse media
4. **Ongoing Monitoring** - Continuous compliance verification

### Risk Levels

- **LOW** - Fully verified, no adverse findings
- **MEDIUM** - Minor issues requiring review
- **HIGH** - Significant concerns requiring investigation
- **CRITICAL** - Immediate action required

## Integration with KoreNet

### Service Registration

The CIS verification service is registered in `Common.Fabric/DependencyInjection.cs`:

```csharp
services.AddScoped<ICISVerificationService, CISVerificationService>();
services.AddScoped<IRegulatoryComplianceService, RegulatoryComplianceService>();
```

### Database Integration

CIS entities are registered in `Fabric.Data/Data/FabricDbContext.cs`:

```csharp
public DbSet<CISRecord> CISRecords { get; set; }
public DbSet<CISOfficerRecord> CISOfficers { get; set; }
public DbSet<CISDocumentRecord> CISDocuments { get; set; }
public DbSet<CISBiometricRecord> CISBiometrics { get; set; }
```

### API Integration

CIS endpoints are exposed via `KoreNet.API/Controllers/CISController.cs` with JWT authentication.

## Document Storage

All KYC/AML documents are stored in the following directory structure:

```
Compliance/KYC_AML_Documents/
├── CIS/
│   └── KORE+CIS+Final+August+2025.docx
├── ProofOfAddress/
│   └── 169+Trichardts+-+Lease.pdf
├── ProofOfIdentity/
│   ├── bryan+id.pdf
│   └── francis_van_heerden_photo.jpg
└── CorporateDocuments/
    └── kore+Collective+DISCLOSURE.jpg
```

## Security Considerations

1. **Data Encryption** - All sensitive data encrypted at rest and in transit
2. **Access Control** - JWT authentication required for all API endpoints
3. **Audit Trail** - All verification activities logged via IAuditTrail
4. **Biometric Security** - Biometric data stored as hashes with original data encrypted
5. **Document Verification** - All uploaded documents verified before acceptance

## Compliance Certification

The system generates comprehensive compliance certificates including:

- Corporate particulars
- Registered addresses
- Board composition
- Key officer information
- Banking details
- KYC/AML verification status
- Regulatory compliance status
- Digital signatures and timestamps

## Usage Examples

### Verify KYC for Kore Collective

```bash
curl -X GET "https://api.korenet.cloud/api/cis/verify-kyc/2020/118214/07" \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  -H "Content-Type: application/json"
```

### Perform AML Screening

```bash
curl -X GET "https://api.korenet.cloud/api/cis/aml-screening/2020/118214/07" \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  -H "Content-Type: application/json"
```

### Generate Compliance Certificate

```bash
curl -X GET "https://api.korenet.cloud/api/cis/certificate/2020/118214/07" \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  -H "Content-Type: application/json"
```

### Comprehensive Verification

```bash
curl -X POST "https://api.korenet.cloud/api/cis/comprehensive-verification" \
  -H "Authorization: Bearer $KORENET_PROD_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{"entityId": "2020/118214/07"}'
```

## Maintenance and Updates

### Document Updates

When updating KYC/AML documents:

1. Upload new documents to appropriate category folder
2. Update CIS database records via API or direct database access
3. Trigger re-verification via `/api/cis/comprehensive-verification`
4. Generate new compliance certificate

### Biometric Updates

When adding or updating biometric data:

1. Capture biometric data using approved methods
2. Store in `cis_biometrics` table with proper encryption
3. Link to officer via passport/SSN
4. Verify biometric data and update verification status

### Officer Changes

When board composition changes:

1. Update `cis_officers` table
2. Add/remove officer records as needed
3. Update CIS document with new officer information
4. Re-generate compliance certificate

## Support and Contact

For questions or issues with the KYC/AML system:

- **Technical Support**: KoreNet Development Team
- **Compliance Officer**: David Andrew Ford (Chief Compliance Officer)
- **System Administrator**: Bryan Wayne Maiden (CEO)

## Version History

- **v1.0.0** (2025-10-30) - Initial KYC/AML system implementation
  - CIS data models and services
  - API endpoints for verification
  - Database schema for CIS, officers, documents, and biometrics
  - Comprehensive compliance certificate generation
  - Integration with RegulatoryComplianceService

---

**Document Generated**: 2025-10-30
**System Version**: KoreNet 77777.7.7
**Compliance Framework**: SARB/FIC/FATF/Basel III-IV
**Entity**: Kore Collective Pty Ltd (2020/118214/07)
