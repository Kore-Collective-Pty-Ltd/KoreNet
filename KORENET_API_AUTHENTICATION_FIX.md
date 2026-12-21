# KoreNet API Authentication Fix - Full Layer Implementation

## Overview

This implementation provides a complete fix for KoreNet API authentication issues that were causing 401 Unauthorized and 404 Not Found errors during vault operations.

## Problem Statement

### 1. 401 Unauthorized (JWT Authentication)

**Root Cause**: Signing key mismatch between client-generated tokens and server-expected tokens.

**Symptoms**:
- API requests returning 401 Unauthorized
- JWT signature validation failures
- "invalid_token" or "signature key not found" errors

### 2. 404 Not Found (Vault Resource)

**Root Cause**: Vault resource doesn't exist before attempting operations like `/sync` or `GET /{vaultId}`.

**Symptoms**:
- Endpoints returning 404 Not Found
- "Resource not found" errors
- Operations failing because vault hasn't been created yet

## Solution Architecture

### Two-Layer Authentication

1. **JWT Bearer Token Authentication**
   - Uses server-signed token from Kubernetes secrets
   - Provides user identity and authorization
   - Required for all API endpoints

2. **LICK HMAC-SHA256 Signature Authentication**
   - Provides request integrity verification
   - Prevents replay attacks with timestamp validation
   - Required for protected vault operations

### Three-Step Workflow

1. **Vault Creation** - Creates the vault resource if it doesn't exist
2. **Wallet Pairing** - Pairs a wallet with the vault
3. **Vault Sync** - Synchronizes vault with master vault

## Implementation Files

### 1. Python Script: `pair_wallet_0x549_infinity_master_vault.py`

**Purpose**: Executes the complete vault operations workflow with proper authentication.

**Features**:
- JWT Bearer token authentication from environment variable
- LICK HMAC-SHA256 signature generation
- Vault creation with conflict handling (409 responses)
- Wallet pairing with proper authentication headers
- Vault synchronization
- Comprehensive error handling and logging
- JSON results output for audit trails

**Configuration**:
```python
API_BASE_URL = "https://api.korenet.cloud"
VAULT_ID = "INFINITY_MASTER_VAULT"
WALLET_ADDRESS = "0x549"
SIGNER_ID = "bryan-maiden"
```

**Environment Variables Required**:
- `JWT_BEARER` - Server-signed JWT token from Kubernetes secrets
- `LICK_HMAC_SECRET` - LICK HMAC key for signature generation

**Usage**:
```bash
# Set environment variables
export JWT_BEARER="eyJhbGciOiJIUzI1NiIsInR5cCI6IkpXVCJ9..."
export LICK_HMAC_SECRET="${KORE_LICK_HMAC_KEY}"  # Set from Azure Key Vault or env

# Run the script
python3 pair_wallet_0x549_infinity_master_vault.py
```

### 2. PowerShell Script: `execute_vault_operations_with_auth_fix.ps1`

**Purpose**: Automates JWT token retrieval from Kubernetes and executes the Python script.

**Features**:
- Fetches server-signed JWT token from Kubernetes secrets
- Handles multiple namespace fallbacks (default → korenet)
- Sets environment variables for Python script
- Executes complete workflow with error handling
- Provides detailed execution summary

**Prerequisites**:
- kubectl configured with AKS cluster access
- Python 3.x installed
- Access to `korenet-jwt-secrets` in Kubernetes

**Usage**:
```powershell
# Run the PowerShell script
.\execute_vault_operations_with_auth_fix.ps1
```

## Authentication Details

### JWT Token Retrieval

**From Kubernetes Secrets**:
```powershell
# Get base64-encoded token
$EncodedToken = kubectl get secret korenet-jwt-secrets -n default -o jsonpath='{.data.korenet-prod-token}'

# Decode from base64
$ValidJWT = [System.Text.Encoding]::UTF8.GetString([System.Convert]::FromBase64String($EncodedToken))

# Set environment variable
$env:JWT_BEARER = $ValidJWT
```

**Token Structure**:
```json
{
  "iss": "korenet.cloud",
  "aud": "api.korenet.cloud",
  "sub": "bryan@korenet.cloud",
  "roles": "transfers.read,transfers.write,korevault.write",
  "permissions": "vault:create,vault:read,vault:update,transfer:execute,blockchain:production",
  "exp": 1756973982
}
```

### LICK Signature Generation

**Algorithm**: HMAC-SHA256

**Message Format**:
```
canonical_json\ntimestamp
```

**Implementation**:
```python
def generate_lick_signature(payload, timestamp):
    canonical_json = json.dumps(payload, separators=(',', ':'))
    message = f"{canonical_json}\n{timestamp}"
    
    signature = hmac.new(
        LICK_KEY.encode('utf-8'),
        message.encode('utf-8'),
        hashlib.sha256
    ).hexdigest()
    
    return signature
```

**Required Headers**:
- `x-lick-ts`: Unix timestamp (seconds)
- `x-lick-sig`: HMAC-SHA256 signature (hex)
- `x-lick-signer`: Signer identifier (e.g., "bryan-maiden")

## API Endpoints

### 1. Vault Creation

**Endpoint**: `POST /api/vault/create`

**Payload**:
```json
{
  "vaultId": "INFINITY_MASTER_VAULT",
  "initialConfiguration": {
    "lockMechanism": "Standard",
    "accessTier": "MASTER"
  },
  "owner": "bryan-maiden"
}
```

**Expected Responses**:
- `200 OK` - Vault created successfully
- `201 Created` - Vault created successfully
- `409 Conflict` - Vault already exists (acceptable, proceed)

### 2. Wallet Pairing

**Endpoint**: `POST /api/vault/pair-wallet`

**Payload**:
```json
{
  "vaultId": "INFINITY_MASTER_VAULT",
  "walletAddress": "0x549",
  "walletType": "ethereum",
  "signer": "bryan-maiden"
}
```

**Expected Response**:
- `200 OK` - Wallet paired successfully

### 3. Vault Sync

**Endpoint**: `GET /api/vault/{vaultId}/sync`

**Expected Response**:
- `200 OK` - Vault synced successfully

## Execution Flow

```
┌─────────────────────────────────────────────────────────────┐
│ PowerShell Script (Windows/kubectl environment)             │
├─────────────────────────────────────────────────────────────┤
│ 1. Fetch JWT token from Kubernetes secrets                  │
│    └─ kubectl get secret korenet-jwt-secrets                │
│ 2. Decode base64 token                                      │
│ 3. Set environment variables (JWT_BEARER, LICK_HMAC_SECRET) │
│ 4. Execute Python script                                    │
└─────────────────────────────────────────────────────────────┘
                            │
                            ▼
┌─────────────────────────────────────────────────────────────┐
│ Python Script (Cross-platform)                              │
├─────────────────────────────────────────────────────────────┤
│ STEP 1: Create Vault                                        │
│    ├─ Generate LICK signature                               │
│    ├─ POST /api/vault/create                                │
│    └─ Handle 200/201/409 responses                          │
│                                                              │
│ STEP 2: Pair Wallet                                         │
│    ├─ Generate LICK signature                               │
│    ├─ POST /api/vault/pair-wallet                           │
│    └─ Verify 200 OK response                                │
│                                                              │
│ STEP 3: Sync Vault                                          │
│    ├─ GET /api/vault/{vaultId}/sync                         │
│    └─ Verify 200 OK response                                │
│                                                              │
│ STEP 4: Save Results                                        │
│    └─ Generate JSON audit file                              │
└─────────────────────────────────────────────────────────────┘
```

## Error Handling

### JWT Authentication Failures

**Symptom**: 401 Unauthorized responses

**Solutions**:
1. Verify JWT token is correctly fetched from Kubernetes
2. Check token expiration (`exp` claim)
3. Verify token signature matches server's expected key
4. Ensure `Authorization: Bearer {token}` header is present

### LICK Signature Failures

**Symptom**: 401 Unauthorized or signature validation errors

**Solutions**:
1. Verify LICK_HMAC_SECRET matches server configuration
2. Check timestamp is current (within skew tolerance)
3. Ensure canonical JSON format (no spaces: `separators=(',', ':')`)
4. Verify newline character between JSON and timestamp

### Vault Not Found (404)

**Symptom**: 404 Not Found on `/sync` or `GET /{vaultId}`

**Solution**: Ensure vault creation step completes successfully before attempting other operations

## Security Considerations

1. **JWT Token Storage**: Never commit JWT tokens to version control
2. **LICK Secret Protection**: Store LICK_HMAC_SECRET securely (Azure Key Vault, Kubernetes secrets)
3. **Timestamp Validation**: Server validates timestamps to prevent replay attacks
4. **HTTPS Only**: All API communication uses HTTPS (TLS 1.2+)
5. **Token Expiration**: JWT tokens have limited lifetime (check `exp` claim)

## Troubleshooting

### Issue: "JWT_BEARER environment variable not set"

**Solution**:
```bash
# Manually set from Kubernetes
export JWT_BEARER=$(kubectl get secret korenet-jwt-secrets -n default -o jsonpath='{.data.korenet-prod-token}' | base64 -d)
```

### Issue: "Vault creation failed with status 404"

**Possible Causes**:
- API endpoint doesn't exist
- Incorrect API base URL
- Network connectivity issues

**Solution**: Verify API endpoint exists and is accessible

### Issue: "Signature verification failed"

**Possible Causes**:
- Incorrect LICK_HMAC_SECRET
- Timestamp skew too large
- Incorrect message format

**Solution**: Verify LICK key and ensure timestamp is current

## Production Deployment

### Prerequisites

1. **Kubernetes Access**: kubectl configured with AKS cluster credentials
2. **Secrets Access**: Permission to read `korenet-jwt-secrets` secret
3. **Python Environment**: Python 3.7+ with `requests` module
4. **Network Access**: Connectivity to `https://api.korenet.cloud`

### Deployment Steps

1. **Clone Repository**:
   ```bash
   git clone https://github.com/Kore-Collective-Pty-Ltd/KoreNet.git
   cd KoreNet
   ```

2. **Install Dependencies**:
   ```bash
   pip3 install requests
   ```

3. **Configure kubectl**:
   ```bash
   az aks get-credentials --resource-group korenetprod --name akskoreneet
   ```

4. **Execute Workflow**:
   ```powershell
   # Windows with PowerShell
   .\execute_vault_operations_with_auth_fix.ps1
   ```
   
   ```bash
   # Linux/macOS
   export JWT_BEARER=$(kubectl get secret korenet-jwt-secrets -n default -o jsonpath='{.data.korenet-prod-token}' | base64 -d)
   export LICK_HMAC_SECRET="${KORE_LICK_HMAC_KEY}"  # Set from Azure Key Vault or env
   python3 pair_wallet_0x549_infinity_master_vault.py
   ```

## Monitoring and Logging

### Output Files

Each execution generates a JSON file with detailed results:

**Filename Format**: `vault_operations_{VAULT_ID}_{timestamp}.json`

**Example**:
```json
{
  "execution_timestamp": "2025-10-31T18:55:00.000000Z",
  "vault_id": "INFINITY_MASTER_VAULT",
  "wallet_address": "0x549",
  "signer": "bryan-maiden",
  "results": {
    "vault_creation": {
      "success": true,
      "timestamp": "2025-10-31T18:55:01.000000Z"
    },
    "wallet_pairing": {
      "success": true,
      "timestamp": "2025-10-31T18:55:03.000000Z"
    },
    "vault_sync": {
      "success": true,
      "timestamp": "2025-10-31T18:55:05.000000Z"
    }
  }
}
```

### Success Indicators

- ✅ Vault Creation: 200 OK or 409 Conflict
- ✅ Wallet Pairing: 200 OK
- ✅ Vault Sync: 200 OK

## References

- **KoreNet API Documentation**: https://api.korenet.cloud/swagger
- **Kubernetes Secrets Management**: https://kubernetes.io/docs/concepts/configuration/secret/
- **HMAC-SHA256 Specification**: RFC 2104
- **JWT Specification**: RFC 7519

## Support

For issues or questions:
- **Email**: bryan@korechain.cloud
- **Repository**: https://github.com/Kore-Collective-Pty-Ltd/KoreNet
- **Documentation**: https://docs.korenet.cloud

## Version History

- **v1.0** (2025-10-31): Initial implementation with JWT and LICK authentication fix
