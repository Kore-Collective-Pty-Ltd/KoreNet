# KoreNet Swagger Documentation Guide

## Overview

KoreNet provides comprehensive API documentation through Swagger/OpenAPI 3.0 specifications with two distinct documentation sets:

1. **Complete KoreNet API** - Full enterprise API including all controllers and endpoints
2. **Open Banking API** - Specialized Open Banking endpoints with regional compliance

## Public Access URLs

### Swagger UI (Interactive Documentation)
- **Main Interface**: `https://api.korenet.cloud/api/swagger`
- **Alternative**: `https://api.korenet.cloud/api/swagger/index.html`

### API Specifications (JSON)
- **Complete API**: `https://api.korenet.cloud/api/swagger/v1/swagger.json`
- **Open Banking API**: `https://api.korenet.cloud/api/swagger/openbanking/swagger.json`

## API Documentation Structure

### Complete KoreNet API (`/swagger/v1/swagger.json`)

**Includes all controllers:**
- **Identity Management** - User authentication and identity services
- **Vault Management** - Vault operations and multi-signature workflows
- **Transfers** - Crypto/fiat transfers and USDT operations
- **DAO Approval Workflow** - Automated payment approval and routing
- **User Onboarding** - Username generation and callable vault creation
- **Open Banking** - Regional compliance and settlement relay

**Key Features:**
- JWT Bearer authentication
- Comprehensive request/response schemas
- Error handling documentation
- Rate limiting information
- Multi-signature validation workflows

### Open Banking API (`/swagger/openbanking/swagger.json`)

**Specialized endpoints for:**
- **Account Information Services (AIS)** - Account data retrieval with consent
- **Payment Initiation Services (PIS)** - Payment processing with regional compliance
- **Settlement Webhooks** - External settlement environment integration
- **Regional Compliance** - PSD2, CMA9, CDR, FFIEC standards
- **Consent Management** - Strong Customer Authentication (SCA)

**Regional Support:**
- **UK (CMA9)** - Open Banking Implementation Entity standards
- **EU (PSD2)** - Payment Services Directive 2 compliance
- **US (FFIEC)** - Federal Financial Institutions Examination Council
- **AU (CDR)** - Consumer Data Right framework
- **Additional regions** - CA, SG, HK, JP support

## Authentication

All endpoints (except webhooks) require JWT Bearer authentication:

```
Authorization: Bearer <jwt_token>
```

**Token Requirements:**
- Valid issuer: `korenet.cloud`
- Valid audience: `api.korenet.cloud`
- Required claims: `sub`, `role`, `name`
- Expiration validation enabled

## Usage Examples

### Accessing Complete API Documentation
```bash
curl -X GET "https://api.korenet.cloud/api/swagger/v1/swagger.json" \
  -H "accept: application/json"
```

### Accessing Open Banking API Documentation
```bash
curl -X GET "https://api.korenet.cloud/api/swagger/openbanking/swagger.json" \
  -H "accept: application/json"
```

### Interactive Testing
1. Navigate to `https://api.korenet.cloud/api/swagger`
2. Select API version from dropdown (v1 or openbanking)
3. Click "Authorize" and enter JWT token
4. Expand endpoint sections to test APIs

## Key Endpoint Categories

### Vault Operations
- `POST /api/vault/create` - Create new vault
- `POST /api/transfer/vault-transfer` - Execute vault transfers
- `POST /api/transfer/crypto-transfer` - Process crypto transfers
- `GET /api/vault/{vaultId}/balance` - Check vault balance

### Open Banking
- `POST /api/open-banking/account-information/accounts` - Get account info
- `POST /api/open-banking/payment-initiation/payments` - Initiate payments
- `GET /api/open-banking/regions/{region}/compliance` - Regional compliance
- `POST /api/open-banking/webhooks/settlement` - Settlement webhooks

### User Management
- `POST /api/onboarding/generate-username` - Generate @korenet.cloud/@korenet.vip usernames
- `POST /api/onboarding/create-callable-vault` - Create callable vault with insurance
- `POST /api/identity/create-user` - Create new user identity
- `POST /api/identity/authenticate` - Authenticate user

### DAO Approval Workflow
- `POST /api/approval/submit-payment` - Submit payment for approval
- `GET /api/approval/dashboard` - View approval dashboard
- `POST /api/approval/approve/{approvalId}` - Approve payment
- `POST /api/approval/reject/{approvalId}` - Reject payment

## Security Features

### Multi-Signature Validation
- ECDSA P-256 curve signatures
- Minimum 2-signature threshold
- Authorized signer validation
- Signature format verification

### Regional Compliance
- Dynamic region detection
- Consent validation per jurisdiction
- Strong Customer Authentication (SCA)
- Payment limit enforcement

### Audit Trail
- Comprehensive operation logging
- Immutable audit records
- Security event tracking
- Compliance reporting

## Error Handling

Standard HTTP status codes with detailed error responses:

```json
{
  "error": "error_code",
  "message": "Human readable error message",
  "details": {
    "field": "validation_error"
  }
}
```

## Rate Limiting

- **API Policy**: 100 requests per minute
- **Queue Limit**: 10 requests
- **Window**: Fixed 1-minute window
- **Headers**: Rate limit information in response headers

## Testing Scripts

Use the provided test scripts to validate API functionality:

```bash
# Test Open Banking API
python3 test-open-banking-api.py

# Test callable vault insurance
python3 test-callable-vault-insurance.py

# Generate and test Swagger documentation
python3 generate-swagger-docs.py
```

## Support

For API documentation issues or questions:
- **Email**: bryan@korenet.cloud
- **Open Banking**: openbanking@korenet.cloud
- **Documentation**: https://korenet.cloud/docs
