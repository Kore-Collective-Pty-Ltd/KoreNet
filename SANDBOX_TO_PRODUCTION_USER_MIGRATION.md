# Sandbox to Production User Migration Pipeline

## Overview

The KoreNet Sandbox-to-Production User Migration Pipeline is a comprehensive system for securely migrating sandbox users to production with full KYC/AML validation, OAuth token generation, role assignment, and regulatory compliance tracking.

## Architecture

```
[SANDBOX ENVIRONMENT]
       │
       ▼
[Validate Sandbox Users] ──> [KYC/AML Check]
       │                           │
       │                           ├─> OFAC Sanctions Screening
       │                           ├─> Basel III/IV Compliance
       │                           └─> FATF Travel Rule Validation
       │
       ▼
[Create Production Users] ──> [Generate OAuth/Auth Tokens]
       │                           │
       │                           ├─> Access Token (JWT)
       │                           ├─> Refresh Token
       │                           └─> API Key
       │
       ▼
[Assign Roles & Permissions in Production]
       │                           
       │                           
       ▼
[Prompt Execution Queue] ──> [Retry & Auto-Correct Logic]
       │                           │
       │                           ├─> Max 3 Retries
       │                           ├─> Exponential Backoff
       │                           └─> Auto-Correction Strategies
       │
       ▼
[Audit & Logging in KoreVault]
       │
       ▼
[Regulatory Compliance & Trace Reports]
       │
       ├─> KYC/AML Certificate
       ├─> Compliance Trace Report
       ├─> Blockchain Anchoring
       └─> Immutable Audit Trail
```

## Components

### 1. UserMigrationService
**Location:** `KoreNet.API/Services/UserMigrationService.cs`

Orchestrates the complete migration workflow:
- Sandbox user validation
- KYC/AML checks with OFAC screening
- Production user creation
- Token generation
- Role assignment
- Audit trail logging

**Key Methods:**
- `MigrateSandboxUserToProductionAsync()` - Main migration workflow
- `ValidateSandboxUserAsync()` - KYC/AML validation
- `CreateProductionUserAsync()` - Production user creation

### 2. ProductionTokenGenerator
**Location:** `KoreNet.API/Services/ProductionTokenGenerator.cs`

Generates OAuth 2.0 compliant tokens for production access:
- **Access Token**: JWT with 1-hour validity
- **Refresh Token**: Encrypted long-lived token
- **API Key**: Production-grade API key (`kn_prod_*`)

**Scopes:**
- `vault.read`, `vault.write`
- `transfer.read`, `transfer.write`
- `blockchain.production`

### 3. RoleAssignmentService
**Location:** `KoreNet.API/Services/RoleAssignmentService.cs`

Manages role-based access control (RBAC):
- Role validation
- Permission level enforcement
- Approval workflow for high-privilege roles

**Role Hierarchy:**
- Level 1: Read operations (`vault.read`, `transfer.read`)
- Level 2: Compliance/audit access
- Level 3: Write operations (`vault.write`, `transfer.write`)
- Level 4: Blockchain production access
- Level 5: Administrative roles (`admin`, `vault_admin`)

### 4. PromptExecutionQueueService
**Location:** `KoreNet.API/Services/PromptExecutionQueueService.cs`

Background service for async execution with retry logic:
- Concurrent queue processing
- Automatic retry (max 3 attempts)
- Exponential backoff (5s, 10s, 15s)
- Auto-correction strategies

**Supported Prompt Types:**
- `VAULT_OPERATION`
- `TRANSFER_OPERATION`
- `COMPLIANCE_CHECK`
- `USER_MIGRATION`

### 5. ComplianceTraceReportService
**Location:** `KoreNet.API/Services/ComplianceTraceReportService.cs`

Generates comprehensive compliance reports:
- Executive summary
- KYC/AML validation details
- OFAC sanctions screening results
- Immutable audit trail
- Regulatory compliance certificates
- Blockchain anchoring proof

**Export Formats:**
- PDF (formatted compliance report)
- JSON (structured data)
- TXT (plain text)

## API Endpoints

### Migration Endpoints

#### POST /api/UserMigration/migrate-sandbox-user
Migrate a sandbox user to production.

**Request:**
```json
{
  "sandboxUserId": "sandbox-user-123",
  "email": "user@example.com",
  "fullName": "John Doe",
  "userType": "standard",
  "requestedPermissions": ["vault.read", "vault.write", "transfer.read"]
}
```

**Response:**
```json
{
  "success": true,
  "productionUserId": "091225ENT/12345678-1234-5678-1234-567812345678",
  "username": "user-prod-1699999999@korenet.cloud",
  "accessToken": "eyJhbGci...",
  "refreshToken": "encrypted_refresh_token",
  "apiKey": "kn_prod_abcdefghijklmnopqrstuvwxyz",
  "assignedRoles": ["vault.read", "vault.write", "transfer.read"],
  "kycAmlCertificate": "encrypted_certificate",
  "message": "User successfully migrated to production environment"
}
```

#### POST /api/UserMigration/validate-sandbox-user
Validate sandbox user KYC/AML compliance.

**Request:**
```json
{
  "userId": "sandbox-user-123"
}
```

**Response:**
```json
{
  "success": true,
  "isValid": true,
  "validationErrors": [],
  "ofacCompliant": true,
  "certificate": "encrypted_certificate_data",
  "proofDocument": "KYC/AML compliance certificate..."
}
```

#### POST /api/UserMigration/create-production-user
Create a new production user.

**Request:**
```json
{
  "email": "user@example.com",
  "fullName": "John Doe",
  "userType": "standard",
  "requestedPermissions": ["vault.read", "transfer.read"],
  "sandboxUserId": "sandbox-user-123",
  "kycAmlProof": "kyc_proof_document"
}
```

### Queue Management Endpoints

#### POST /api/UserMigration/queue/execute-prompt
Enqueue a prompt for async execution.

**Request:**
```json
{
  "userId": "user-123",
  "promptType": "VAULT_OPERATION",
  "parameters": {
    "vaultId": "vault-123",
    "operation": "create"
  }
}
```

**Response:**
```json
{
  "success": true,
  "executionId": "exec-uuid-123",
  "status": "QUEUED",
  "message": "Prompt queued for execution",
  "statusEndpoint": "/api/UserMigration/queue/status/exec-uuid-123"
}
```

#### GET /api/UserMigration/queue/status/{executionId}
Get execution status for a queued prompt.

**Response:**
```json
{
  "success": true,
  "executionId": "exec-uuid-123",
  "status": "COMPLETED",
  "result": "Vault operation completed for user user-123",
  "errorMessage": null,
  "enqueuedAt": "2025-10-09T10:00:00Z",
  "startedAt": "2025-10-09T10:00:01Z",
  "completedAt": "2025-10-09T10:00:03Z",
  "autoCorrectionApplied": false,
  "correctionDetails": []
}
```

#### GET /api/UserMigration/queue/status
Get overall queue status (admin only).

**Response:**
```json
{
  "success": true,
  "queueSize": 5,
  "statuses": [
    {
      "executionId": "exec-uuid-1",
      "status": "PROCESSING",
      "enqueuedAt": "2025-10-09T10:00:00Z",
      "completedAt": null,
      "retryCount": 0
    }
  ]
}
```

## Migration Workflow

### Step 1: Sandbox User Validation
The system validates the sandbox user with comprehensive KYC/AML checks:
- OFAC sanctions screening (exact, fuzzy, and alias matching)
- Blocked entity detection
- High-risk entity identification
- Risk score calculation

### Step 2: Production User Creation
Upon successful validation:
- Generate unique production user ID (KoreID format)
- Create production username (`{email}-prod-{timestamp}@korenet.cloud`)
- Encrypt sensitive data (email, full name)
- Mark user as compliance-verified

### Step 3: OAuth Token Generation
Generate production-ready authentication tokens:
- **Access Token**: JWT with claims (sub, iss, aud, roles, scopes)
- **Refresh Token**: Encrypted long-lived token
- **API Key**: Production API key with `kn_prod_` prefix

### Step 4: Role Assignment
Assign roles based on requested permissions:
- Validate each permission against role definitions
- Check permission levels and approval requirements
- Assign approved roles
- Log denied roles for manual review

### Step 5: Audit Trail
Log all migration events:
- Sandbox user validation
- KYC/AML checks
- OFAC screening results
- Production user creation
- Token generation
- Role assignment
- Migration completion

### Step 6: Compliance Report Generation
Generate comprehensive trace report:
- Executive summary
- KYC/AML validation details
- OFAC screening results
- Regulatory compliance certificates
- Blockchain anchoring proof
- Digital signatures

## Retry & Auto-Correction Logic

The system includes intelligent retry mechanisms:

### Retry Strategy
- Maximum 3 retry attempts
- Exponential backoff: 5s, 10s, 15s
- Per-attempt auto-correction

### Auto-Correction Rules
1. **Timeout Errors**: Increase timeout threshold
2. **Validation Errors**: Apply default values or sanitize input
3. **Permission Errors**: Adjust permission scope
4. **Network Errors**: Retry with connection pooling

### Error Handling
Failed operations return detailed error information:
- Stage where failure occurred
- Error message
- Validation errors
- Retry count
- Auto-correction details

## Regulatory Compliance

### Frameworks Supported
- **FATF**: Financial Action Task Force - Travel Rule compliance
- **OFAC**: Office of Foreign Assets Control - Sanctions screening
- **Basel III/IV**: Capital and liquidity requirements
- **KYC/AML**: Know Your Customer / Anti-Money Laundering
- **GDPR**: General Data Protection Regulation

### Compliance Features
- Blockchain-anchored audit trails
- Immutable compliance certificates
- RSA-4096 digital signatures
- Real-time OFAC screening
- Automated compliance reporting

## Security Features

### Encryption
- All sensitive data encrypted at rest
- TLS 1.3 for data in transit
- Azure Key Vault integration for key management

### Authentication
- Multi-factor authentication support
- JWT with RSA-4096 signatures
- Token rotation and revocation

### Authorization
- Role-based access control (RBAC)
- Permission-level enforcement
- Approval workflows for high-privilege operations

### Audit
- Immutable audit trail
- Blockchain anchoring
- Cryptographic proof of compliance

## Deployment

### Service Registration
Services are registered in `Program.cs`:
```csharp
builder.Services.AddScoped<IUserMigrationService, UserMigrationService>();
builder.Services.AddScoped<IProductionTokenGenerator, ProductionTokenGenerator>();
builder.Services.AddScoped<IRoleAssignmentService, RoleAssignmentService>();
builder.Services.AddSingleton<IPromptExecutionQueueService, PromptExecutionQueueService>();
builder.Services.AddHostedService<PromptExecutionQueueService>();
builder.Services.AddScoped<IComplianceTraceReportService, ComplianceTraceReportService>();
```

### Dependencies
- Common.Fabric.Compliance (Regulatory compliance engine)
- Common.Fabric.Audit (Audit trail)
- Common.Fabric.Security (Encryption, LICK keys)
- Common.Fabric.Services (KoreID generation)

### Configuration
Add to `appsettings.Production.json`:
```json
{
  "JWT": {
    "SecretKey": "KoreNet-Enterprise-JWT-Secret-Key-2024-Production-Grade",
    "Issuer": "korenet.cloud",
    "Audience": "api.korenet.cloud"
  },
  "UserMigration": {
    "MaxRetries": 3,
    "RetryDelaySeconds": 5,
    "EnableAutoCorrection": true
  }
}
```

## Testing

### Unit Tests
Test each component independently:
- UserMigrationService
- ProductionTokenGenerator
- RoleAssignmentService
- PromptExecutionQueueService
- ComplianceTraceReportService

### Integration Tests
Test end-to-end migration workflow:
- Sandbox to production migration
- KYC/AML validation
- Token generation
- Role assignment
- Queue processing

### Compliance Tests
Verify regulatory compliance:
- OFAC screening accuracy
- Basel III/IV calculations
- FATF Travel Rule compliance
- Audit trail integrity

## Monitoring

### Metrics
- Migration success rate
- KYC/AML validation pass rate
- Average migration time
- Queue processing time
- Auto-correction effectiveness

### Logging
All operations logged with structured logging:
- Migration events
- Validation results
- Token generation
- Role assignments
- Queue processing
- Auto-corrections
- Errors and retries

### Alerts
Configure alerts for:
- Failed migrations
- OFAC screening failures
- Queue processing delays
- High retry rates
- Auto-correction failures

## Support

For issues or questions:
- Technical Support: bryan@korenet.cloud
- Compliance Inquiries: compliance@korenet.cloud
- Documentation: https://docs.korenet.cloud
- API Reference: https://api.korenet.cloud/swagger

## License

Copyright © 2024 Kore Collective Pty Ltd. All rights reserved.
