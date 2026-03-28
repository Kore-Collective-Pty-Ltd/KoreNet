# ISO 20022 Migration Guide for KoreNet

## Overview

This guide documents the migration from legacy SWIFT MT103/MT202 formats to ISO 20022 XML (MX) messages for KoreNet's payment processing infrastructure. The implementation provides a comprehensive E2E SWIFT API with validation, enrichment, tracking, and error handling capabilities.

## Architecture

### Components

The ISO 20022 implementation consists of six main components:

1. **ISO 20022 Models** (`Models/ISO20022Models.cs`)
   - pain.001.001.09 (Customer Credit Transfer Initiation)
   - pacs.008.001.08 (Financial Institution Credit Transfer)
   - Request/Response models for API integration

2. **Validation Service** (`Services/ISO20022ValidationService.cs`)
   - Pre-send validation with BIC/currency/UETR validation
   - Field format and length validation
   - Automatic UETR generation (UUID v4)
   - Amount precision validation

3. **Data Enrichment Service** (`Services/ISO20022DataEnrichmentService.cs`)
   - Automated BIC lookup and enrichment
   - Country and currency code enrichment
   - SWIFTRef integration support
   - Internal reference data caching

4. **SWIFT gpi Tracker Service** (`Services/SwiftGpiTrackerService.cs`)
   - Real-time payment tracking via UETR
   - Callback registration for status updates
   - Polling support with configurable intervals
   - Status history tracking

5. **Error Mapper Service** (`Services/SwiftErrorMapperService.cs`)
   - Comprehensive SWIFT error code mapping
   - Actionable guidance for each error
   - Retry strategy recommendations
   - Error severity classification

6. **E2E Orchestrator Service** (`Services/ISO20022OrchestratorService.cs`)
   - End-to-end payment processing workflow
   - XML message generation (pain.001 and pacs.008)
   - SWIFT network transmission
   - Ledger and dashboard updates

### E2E Flow Architecture

```
Client JSON Payload
   ↓
Validation Layer (BIC, ISO fields, UETR)
   ↓
Data Enrichment (auto BIC/currency fill)
   ↓
JSON → ISO 20022 XML Mapper
   ↓
SWIFT Connector API (CBPR+ or GPI)
   ↓
Track Status via GPI / Error Mapper
   ↓
Ledger Update + Dashboard
```

## API Endpoints

### 1. Process ISO 20022 Payment

**Endpoint:** `POST /api/swift/iso20022/payment`

**Authorization:** Requires `TransfersWrite` policy

**Request Body:**
```json
{
  "endToEndId": "PAY-20250121-0001",
  "instructionId": "INST-20250121-0001",
  "uetr": "550e8400-e29b-41d4-a716-446655440000",
  "amount": 100000.00,
  "currency": "USD",
  "debtor": {
    "name": "KoreNet Payment Gateway",
    "bic": "KORENETVXXX",
    "country": "ZA",
    "iban": "ZA1234567890123456789",
    "addressLine1": "123 Financial District"
  },
  "creditor": {
    "name": "Beneficiary Bank",
    "bic": "HSBCGB2LXXX",
    "country": "GB",
    "iban": "GB29NWBK60161331926819",
    "addressLine1": "456 Banking Street"
  },
  "remittanceInformation": "Payment for services",
  "signers": ["bryan-maiden", "general-benjii"],
  "approvedExecution": true
}
```

**Response:**
```json
{
  "success": true,
  "messageId": "550e8400-e29b-41d4-a716-446655440000",
  "transactionId": "210121/01-TXN-A1B2-C3D4-E5F6789012AB",
  "uetr": "550e8400-e29b-41d4-a716-446655440000",
  "status": "ACSP",
  "validationResults": {
    "IsValid": "True",
    "ErrorCount": "0",
    "WarningCount": "1"
  },
  "enrichmentResults": {
    "Creditor.CountryName": "United Kingdom",
    "Currency.Name": "US Dollar"
  },
  "gpiTracking": {
    "uetr": "550e8400-e29b-41d4-a716-446655440000",
    "status": "ACSP",
    "lastUpdated": "2025-01-21T10:30:00Z",
    "statusHistory": [
      {
        "status": "ACSP",
        "timestamp": "2025-01-21T10:30:00Z",
        "bic": "KORENETVXXX",
        "message": "Payment initiated"
      }
    ]
  }
}
```

### 2. Track Payment by UETR

**Endpoint:** `GET /api/swift/iso20022/track/{uetr}`

**Authorization:** Requires `TransfersRead` policy

**Response:**
```json
{
  "uetr": "550e8400-e29b-41d4-a716-446655440000",
  "status": "ACCC",
  "lastUpdated": "2025-01-21T11:00:00Z",
  "statusHistory": [
    {
      "status": "ACCC",
      "timestamp": "2025-01-21T11:00:00Z",
      "bic": "HSBCGB2LXXX",
      "message": "Payment completed"
    },
    {
      "status": "ACSP",
      "timestamp": "2025-01-21T10:30:00Z",
      "bic": "KORENETVXXX",
      "message": "Payment initiated"
    }
  ]
}
```

### 3. Get Error Mapping

**Endpoint:** `GET /api/swift/error-map/{errorCode}`

**Authorization:** Anonymous

**Response:**
```json
{
  "code": "T27",
  "category": "Transaction",
  "meaning": "Invalid BIC",
  "description": "The BIC (Bank Identifier Code) provided is invalid or not recognized in the SWIFT network",
  "internalAction": "Revalidate destination bank BIC",
  "userAction": "Verify the beneficiary bank's BIC code with the recipient",
  "severity": "High",
  "isRetryable": true,
  "retryStrategy": "Update BIC and resubmit"
}
```

### 4. Generate pain.001 XML

**Endpoint:** `POST /api/swift/iso20022/generate/pain001`

**Authorization:** Requires `TransfersWrite` policy

**Request Body:** Same as Process ISO 20022 Payment

**Response:** XML document (Content-Type: application/xml)

### 5. Generate pacs.008 XML

**Endpoint:** `POST /api/swift/iso20022/generate/pacs008`

**Authorization:** Requires `TransfersWrite` policy

**Request Body:** Same as Process ISO 20022 Payment

**Response:** XML document (Content-Type: application/xml)

## Configuration

### appsettings.json

```json
{
  "ISO20022": {
    "Enabled": true,
    "MessageFormats": {
      "Pain001": {
        "Enabled": true,
        "Version": "pain.001.001.09",
        "Namespace": "urn:iso:std:iso:20022:tech:xsd:pain.001.001.09"
      },
      "Pacs008": {
        "Enabled": true,
        "Version": "pacs.008.001.08",
        "Namespace": "urn:iso:std:iso:20022:tech:xsd:pacs.008.001.08"
      }
    },
    "Validation": {
      "Enabled": true,
      "StrictMode": true,
      "AutoGenerateUETR": true,
      "ValidateBIC": true,
      "ValidateCurrency": true,
      "ValidateCountry": true,
      "ValidateIBAN": true,
      "MaxAmountPrecision": 2
    },
    "DataEnrichment": {
      "Enabled": true,
      "AutoEnrichBIC": true,
      "AutoEnrichCountry": true,
      "AutoEnrichCurrency": true,
      "UseInternalReferenceData": true,
      "UseSWIFTRef": false,
      "SWIFTRefApiUrl": "https://swiftref.swift.com/api/v1",
      "SWIFTRefApiKey": "",
      "CacheExpirationMinutes": 1440
    }
  },
  "SwiftNetwork": {
    "EnableTransmission": false,
    "CBPR": {
      "Enabled": true,
      "GatewayUrl": "https://cbpr-gateway.swift.com/api/v1",
      "ApiKey": "",
      "UseMTLS": true,
      "CertificatePath": "",
      "CertificatePassword": "",
      "TimeoutSeconds": 30,
      "RetryAttempts": 3,
      "RetryIntervalSeconds": 5
    },
    "MessageTypes": {
      "MT103": true,
      "MT202": true,
      "Pain001": true,
      "Pacs008": true
    }
  },
  "SwiftGpi": {
    "Enabled": true,
    "ApiUrl": "https://gpi-tracker.swift.com/api/v1",
    "ApiKey": "",
    "EnableTracking": true,
    "EnableCallbacks": true,
    "CallbackUrl": "https://api.korenet.cloud/api/swift/gpi/callback",
    "PollingEnabled": true,
    "PollingIntervalSeconds": 8,
    "PollingMaxAttempts": 10,
    "PollingTimeoutSeconds": 180
  },
  "SwiftErrorMapping": {
    "Enabled": true,
    "AutoMapErrors": true,
    "ProvideActionableGuidance": true,
    "LogUnmappedErrors": true
  }
}
```

## SWIFT Error Codes

### Transaction Errors (T-series)

| Code | Meaning | Action | Retryable |
|------|---------|--------|-----------|
| T27 | Invalid BIC | Revalidate destination bank BIC | Yes |
| T44 | Missing mandatory field | Check XML tag path and populate | Yes |
| T51 | Invalid field format | Validate against ISO 20022 schema | Yes |
| T52 | Field length exceeded | Truncate or abbreviate content | Yes |

### Network Errors (N-series)

| Code | Meaning | Action | Retryable |
|------|---------|--------|-----------|
| N12 | Invalid currency | Fix currency code to ISO 4217 | Yes |
| N24 | Duplicate message | Generate new unique reference | Yes |
| N50 | Network timeout | Retry with exponential backoff | Yes |

### Delivery Errors (D-series)

| Code | Meaning | Action | Retryable |
|------|---------|--------|-----------|
| D54 | Account closed | Contact beneficiary for new account | No |
| D55 | Account blocked | Contact beneficiary bank | No |
| D56 | Invalid account number | Verify account number | Yes |

### Compliance Errors (C-series)

| Code | Meaning | Action | Retryable |
|------|---------|--------|-----------|
| C01 | Sanctions screening failure | Escalate to compliance team | No |
| C02 | AML check failed | Provide additional documentation | No |
| C03 | KYC information missing | Submit KYC documents | Yes |

### Amount Errors (A-series)

| Code | Meaning | Action | Retryable |
|------|---------|--------|-----------|
| A01 | Insufficient funds | Ensure sufficient balance | Yes |
| A02 | Amount exceeds limit | Split or request limit increase | Yes |
| A03 | Invalid amount format | Correct amount precision | Yes |

## SWIFT gpi Status Codes

| Code | Description | Final State |
|------|-------------|-------------|
| ACSP | Accepted Settlement In Process | No |
| ACCC | Accepted Settlement Completed | Yes |
| RJCT | Rejected | Yes |
| PDNG | Pending | No |
| CANC | Cancelled | Yes |
| ACWC | Accepted With Change | No |
| PART | Partially Accepted | No |

## Validation Rules

### BIC Format
- 6 letters (institution code)
- 2 letters/digits (country code)
- 2 letters/digits (location code)
- Optional 3 letters/digits (branch code)
- Example: `HSBCGB2LXXX`

### Currency Format
- 3 uppercase letters (ISO 4217)
- Examples: `USD`, `EUR`, `GBP`, `ZAR`

### Country Format
- 2 uppercase letters (ISO 3166-1 alpha-2)
- Examples: `US`, `GB`, `DE`, `ZA`

### UETR Format
- UUID v4 format
- Example: `550e8400-e29b-41d4-a716-446655440000`

### IBAN Format
- 2 letters (country code)
- 2 digits (check digits)
- Up to 30 alphanumeric characters
- Example: `GB29NWBK60161331926819`

### Amount Validation
- Must be greater than zero
- Maximum value: 999,999,999,999.99
- Precision: 2 decimal places (except JPY, KRW)

## Migration Steps

### Phase 1: Enable ISO 20022 Support (Current)
1. ✅ Deploy ISO 20022 models and services
2. ✅ Configure validation and enrichment
3. ✅ Enable gpi tracking
4. ✅ Configure error mapping
5. ✅ Test with sample transactions

### Phase 2: Parallel Operation
1. Run ISO 20022 alongside legacy MT103/MT202
2. Monitor and compare results
3. Gradually increase ISO 20022 traffic
4. Validate all edge cases

### Phase 3: Full Migration
1. Deprecate MT103/MT202 endpoints
2. Migrate all clients to ISO 20022
3. Update documentation
4. Decommission legacy systems

## Testing

### Sample Test Request

```bash
curl -X POST https://api.korenet.cloud/api/swift/iso20022/payment \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json" \
  -d '{
    "endToEndId": "TEST-20250121-0001",
    "instructionId": "TEST-INST-0001",
    "amount": 1000.00,
    "currency": "USD",
    "debtor": {
      "name": "Test Sender",
      "bic": "KORENETVXXX",
      "country": "ZA",
      "accountNumber": "1234567890"
    },
    "creditor": {
      "name": "Test Receiver",
      "bic": "HSBCGB2LXXX",
      "country": "GB",
      "iban": "GB29NWBK60161331926819"
    },
    "remittanceInformation": "Test payment",
    "approvedExecution": true
  }'
```

### Track Payment

```bash
curl -X GET https://api.korenet.cloud/api/swift/iso20022/track/550e8400-e29b-41d4-a716-446655440000 \
  -H "Authorization: Bearer YOUR_JWT_TOKEN"
```

## Troubleshooting

### Common Issues

1. **Validation Failures**
   - Check BIC format (must be 8 or 11 characters)
   - Verify currency code (must be ISO 4217)
   - Ensure amount precision is correct

2. **Enrichment Issues**
   - Verify SWIFTRef API configuration
   - Check cache expiration settings
   - Review internal reference data

3. **Tracking Failures**
   - Confirm UETR is valid UUID v4
   - Check gpi API credentials
   - Verify callback URL is accessible

4. **Transmission Errors**
   - Review SWIFT network configuration
   - Check CBPR+ gateway credentials
   - Verify mTLS certificates

## Support

For issues or questions:
- Email: support@korenet.cloud
- Documentation: https://docs.korenet.cloud
- API Reference: https://api.korenet.cloud/swagger

## Version History

- **v77777.7.7** (2025-01-21): Initial ISO 20022 implementation
  - pain.001.001.09 support
  - pacs.008.001.08 support
  - Validation and enrichment services
  - SWIFT gpi tracking
  - Error mapping and guidance
