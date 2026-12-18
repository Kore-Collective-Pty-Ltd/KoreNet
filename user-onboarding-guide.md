# KoreNet User Onboarding & Signature Generation Guide

## Overview
Complete user onboarding process for KoreNet with automatic username generation and cryptographic signature key creation.

## User Registration Process

### Step 1: User Registration
```bash
POST /api/onboarding/register
Content-Type: application/json

{
  "preferredName": "Bryan Maiden",
  "email": "bmaiden@gdcbs.org",
  "userType": "vip",
  "requestedVaultAccess": ["kcsa", "general"]
}
```

**Response:**
```json
{
  "success": true,
  "userId": "12345678-1234-5678-9abc-123456789012",
  "username": "bryan.maiden@korenet.vip",
  "publicKey": "0x04a1b2c3d4e5f6789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890",
  "requiresApproval": true,
  "message": "Registration submitted for approval. You will receive credentials once approved."
}
```

### Step 2: Username Generation Rules

**Standard Users (@korenet.cloud):**
- Format: `{preferred.name}@korenet.cloud`
- Example: `john.smith@korenet.cloud`
- Auto-approved for basic operations

**VIP Users (@korenet.vip):**
- Format: `{preferred.name}@korenet.vip`
- Example: `bryan.maiden@korenet.vip`
- Requires admin approval for vault access

**Collision Handling:**
- If username exists, append counter: `bryan.maiden.2@korenet.vip`
- Automatic increment until unique username found

### Step 3: Admin Approval (VIP/Vault Access)
```bash
POST /api/onboarding/approve-user
Authorization: Bearer {admin-jwt-token}
Content-Type: application/json

{
  "userId": "12345678-1234-5678-9abc-123456789012",
  "approvedVaultAccess": ["kcsa", "general"]
}
```

## Signature Generation Workflow

### Step 1: Generate Signing Certificate
```bash
POST /api/onboarding/generate-signing-certificate
Authorization: Bearer {user-jwt-token}
Content-Type: application/json

{
  "operations": ["crypto_withdrawal", "vault_transfer"],
  "validityMinutes": 15
}
```

**Response:**
```json
{
  "success": true,
  "certificateId": "cert-12345678-1234-5678-9abc-123456789012",
  "certificate": "encrypted-certificate-data",
  "validUntil": "2025-07-02T01:37:48Z",
  "operations": ["crypto_withdrawal", "vault_transfer"]
}
```

### Step 2: Sign Transfer Payload
```bash
POST /api/onboarding/sign-payload
Authorization: Bearer {user-jwt-token}
Content-Type: application/json

{
  "payload": "{\"fromVaultId\":\"12345678-1234-5678-9abc-123456789012\",\"toAddress\":\"0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5\",\"amount\":1000.0,\"currency\":\"USDT\"}",
  "algorithm": "ECDSA-SHA256"
}
```

**Response:**
```json
{
  "success": true,
  "signature": "3045022100a1b2c3d4e5f6789012345678901234567890123456789012345678901234567890022034567890123456789012345678901234567890123456789012345678901234567890",
  "signatureId": "sig-12345678-1234-5678-9abc-123456789012",
  "publicKey": "0x04a1b2c3d4e5f6789012345678901234567890123456789012345678901234567890123456789012345678901234567890123456789012345678901234567890",
  "algorithm": "ECDSA-SHA256",
  "timestamp": "2025-07-02T01:22:48Z"
}
```

## Complete USDT Transfer with Generated Signatures

### Step 1: Register Bryan Maiden
```bash
curl -X POST "https://api.korenet.cloud/api/onboarding/register" \
  -H "Content-Type: application/json" \
  -d '{
    "preferredName": "Bryan Maiden",
    "email": "bmaiden@gdcbs.org", 
    "userType": "vip",
    "requestedVaultAccess": ["kcsa"]
  }'
```

### Step 2: Admin Approval
```bash
curl -X POST "https://api.korenet.cloud/api/onboarding/approve-user" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer {admin-jwt}" \
  -d '{
    "userId": "{bryan-user-id}",
    "approvedVaultAccess": ["kcsa"]
  }'
```

### Step 3: Generate Signing Certificate
```bash
curl -X POST "https://api.korenet.cloud/api/onboarding/generate-signing-certificate" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer {bryan-jwt}" \
  -d '{
    "operations": ["crypto_withdrawal"],
    "validityMinutes": 15
  }'
```

### Step 4: Sign USDT Transfer Payload
```bash
curl -X POST "https://api.korenet.cloud/api/onboarding/sign-payload" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer {bryan-jwt}" \
  -d '{
    "payload": "{\"fromVaultId\":\"12345678-1234-5678-9abc-123456789012\",\"toAddress\":\"0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5\",\"amount\":1000.0,\"currency\":\"USDT\",\"transferType\":\"crypto_withdrawal\",\"timestamp\":\"2025-07-02T01:22:48Z\"}",
    "algorithm": "ECDSA-SHA256"
  }'
```

### Step 5: Execute USDT Transfer with Real Signatures
```bash
curl -X POST "https://api.korenet.cloud/api/transfer/crypto-transfer" \
  -H "Content-Type: application/json" \
  -H "Authorization: Bearer {bryan-jwt}" \
  -d '{
    "request": {
      "fromVaultId": "12345678-1234-5678-9abc-123456789012",
      "toAddress": "0x681Fe3b722Ae6E85971b6a8C1a96Ce60A579A9a5",
      "amount": 1000.0,
      "currency": "USDT",
      "signers": ["bryan.maiden@korenet.vip", "cfo.signatory@korenet.vip"],
      "signatures": [
        {
          "signer": "bryan.maiden@korenet.vip",
          "signature": "{generated-signature-from-step-4}",
          "publicKey": "{bryan-public-key}",
          "algorithm": "ECDSA-SHA256",
          "timestamp": "2025-07-02T01:22:48Z"
        },
        {
          "signer": "cfo.signatory@korenet.vip",
          "signature": "{cfo-generated-signature}",
          "publicKey": "{cfo-public-key}",
          "algorithm": "ECDSA-SHA256",
          "timestamp": "2025-07-02T01:22:48Z"
        }
      ]
    }
  }'
```

## Security Features

### Cryptographic Key Generation
- **Algorithm**: ECDSA with P-256 curve
- **Key Size**: 256-bit private keys
- **Format**: Base64 encoded for storage
- **Encryption**: Private keys encrypted with AES-256

### Certificate Management
- **Validity**: 15-minute short-lived certificates
- **Operations**: Scoped to specific vault operations
- **Revocation**: Automatic expiry prevents misuse
- **Audit Trail**: All certificate generation logged

### Signature Validation
- **Hash Algorithm**: SHA-256 for payload hashing
- **Signature Format**: DER-encoded ECDSA signatures
- **Public Key Verification**: Cryptographic signature validation
- **Timestamp Validation**: Signatures must be recent (within 15 minutes)

## Domain Configuration

### @korenet.cloud (Standard Users)
- Basic vault operations
- Standard transfer limits
- Auto-approval for registration
- Community-level access

### @korenet.vip (VIP Users)
- KCSA vault access
- High-value transfer authorization
- Admin approval required
- Director-level privileges

## Integration Points

### Existing Systems
- **PayLockX**: Vault management integration
- **KoreID**: Identity verification
- **LICK**: Liquidity extraction operations
- **Audit Trail**: Comprehensive logging

### API Endpoints
- `/api/onboarding/register` - User registration
- `/api/onboarding/approve-user` - Admin approval
- `/api/onboarding/generate-signing-certificate` - Certificate generation
- `/api/onboarding/sign-payload` - Payload signing
- `/api/transfer/*` - Transfer operations with signatures

## Next Steps for Bryan

1. **Deploy Onboarding Controller**: Add to KoreNet API
2. **Register as VIP User**: Use preferred name "Bryan Maiden"
3. **Admin Approval**: Approve KCSA vault access
4. **Generate Signatures**: Create real cryptographic signatures
5. **Execute USDT Transfer**: Complete 1000 USDT transfer with valid signatures

This system provides complete user onboarding with automatic username generation and cryptographic signature capabilities for secure vault operations.
