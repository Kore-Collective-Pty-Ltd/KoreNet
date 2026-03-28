# KoreNet Cryptocurrency Vault Withdrawal System - Complete Analysis

## Executive Summary
This document provides a comprehensive analysis of the KoreNet cryptocurrency withdrawal system, including API routes, authentication requirements, necessary keys/secrets, and detailed backend processing flow.

---

## Table of Contents
1. [API Endpoints](#api-endpoints)
2. [Authentication & Authorization](#authentication--authorization)
3. [Required Keys and Secrets](#required-keys-and-secrets)
4. [Backend Processing Flow](#backend-processing-flow)
5. [Multi-Signature Requirements](#multi-signature-requirements)
6. [Testing Routes](#testing-routes)

---

## 1. API Endpoints

### Primary Crypto Transfer Endpoint
**Endpoint:** `POST /api/Transfer/crypto-transfer`  
**Base URL:** `https://api.korenet.cloud`  
**Authorization:** Required (Bearer JWT Token)  
**Policy:** Default authorization

#### Request Payload Structure
```json
{
  "fromVaultId": "LIQUIDITY-BRIDGE",
  "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
  "amount": 30.0,
  "currency": "BTC",
  "signers": ["Bryan Wayne Maiden", "General Benjii"],
  "signatures": [],
  "transferType": "crypto-withdrawal",
  "description": "Production Bitcoin Transfer from Liquidity Bridge",
  "timestamp": "2024-01-01T00:00:00Z"
}
```

### Legacy Crypto Transfer Endpoint (Public)
**Endpoint:** `POST /api/Transfer/crypto-transfer-legacy`  
**Base URL:** `https://api.korenet.cloud`  
**Authorization:** AllowAnonymous (but requires approval signatures)

#### Request Payload Structure
```json
{
  "fromVaultId": "LIQUIDITY-BRIDGE",
  "toAddress": "0xEaf8A7F6B854Afd5399a2c7dfe1458EAa3EEed3c",
  "amount": 1000000000.0,
  "currency": "USDT",
  "signers": ["bryan-maiden", "general-benjii"],
  "approvedExecution": true,
  "overrideApproval": true
}
```

**Important:** For approved execution, both `bryan-maiden` AND `general-benjii` must be in the signers array.

### Liquidity Bridge Crypto Transfer Endpoint
**Endpoint:** `POST /api/Transfer/liquidity-bridge-crypto-transfer`  
**Base URL:** `https://api.korenet.cloud`  
**Authorization:** Required

#### Request Payload Structure
```json
{
  "sourceBridge": "LIQUIDITY-BRIDGE",
  "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
  "amount": 30.0,
  "currency": "BTC",
  "network": "mainnet",
  "signers": ["Bryan Wayne Maiden", "General Benjii"],
  "approvedExecution": true
}
```

### Supported Currencies
- **BTC** (Bitcoin) - Network: Bitcoin Mainnet
- **USDT** (Tether USD) - Network: Ethereum / TRC20
- **ETH** (Ethereum) - Network: Ethereum Mainnet

### Response Structure
```json
{
  "success": true,
  "transferId": "TXN-12345678",
  "blockchainTxId": "abc123...xyz789",
  "message": "Transfer completed successfully"
}
```

---

## 2. Authentication & Authorization

### JWT Token-Based Authentication

#### Authentication Flow
1. **Obtain Azure Access Token** (using Service Principal)
2. **Retrieve JWT Secrets** from Azure Key Vault
3. **Generate JWT Token** using retrieved secret
4. **Include JWT Token** in API requests

### Azure Service Principal Configuration
The system requires an Azure Service Principal stored in environment variable:

**Environment Variable:** `Azure_Service_Principal`

**Structure:**
```json
{
  "clientId": "your-client-id",
  "clientSecret": "your-client-secret",
  "tenantId": "your-tenant-id"
}
```

### Azure Access Token Request
**Endpoint:** `https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/token`

**Payload:**
```
grant_type=client_credentials
client_id={clientId}
client_secret={clientSecret}
scope=https://vault.azure.net/.default
```

### JWT Token Generation Process

#### Step 1: Retrieve Secret from Key Vault
**Azure Key Vault URL:** `https://koreconfigsa.vault.azure.net`

**API Call:**
```
GET https://koreconfigsa.vault.azure.net/secrets/{secret_name}?api-version=7.4
Authorization: Bearer {azure_access_token}
```

#### Step 2: Process JWT Secret
The secret undergoes special processing to match server-side logic:

```python
def process_jwt_secret(secret_value):
    # Try to decode as base64
    try:
        decoded_secret = base64.b64decode(secret_value)
        secret_string = decoded_secret.decode('utf-8')
        
        # Try double base64 decode
        try:
            key_bytes = base64.b64decode(secret_string)
        except:
            key_bytes = decoded_secret
    except:
        key_bytes = secret_value.encode('utf-8')
    
    # Ensure key length is 16, 24, or 32 bytes
    if len(key_bytes) not in [16, 24, 32]:
        key_bytes = hashlib.sha256(key_bytes).digest()
    
    return key_bytes
```

#### Step 3: Generate JWT Token
**Algorithm:** HS256 (HMAC-SHA256)

**Required Claims:**
```json
{
  "iss": "korenet.cloud",
  "aud": "api.korenet.cloud",
  "exp": 1234567890,  // Expiration timestamp
  "iat": 1234567890,  // Issued at timestamp
  "sub": "bryan@korenet.cloud",
  "email": "bryan@korenet.cloud",
  "username": "bryan@korenet.cloud",
  "role": "superadmin",
  "roles": ["superadmin", "transfers.read", "transfers.write"],
  "permissions": ["blockchain:mainnet", "transfer:execute", "liquidity:bridge"]
}
```

#### Step 4: Include in API Request
**Header:**
```
Authorization: Bearer {jwt_token}
Content-Type: application/json
```

### Alternative Authentication Methods
The system also accepts:

1. **X-API-Key Header** with JWT token directly
2. **X-Auth-Token Header** with JWT token
3. **Bearer Token** in Authorization header

---

## 3. Required Keys and Secrets

### Azure Key Vault Secrets

#### Primary Secrets
Located in: `https://koreconfigsa.vault.azure.net`

1. **JWT-API-KEY**
   - Purpose: Main JWT signing key
   - Format: Base64 encoded
   - Used for: Generating authentication tokens

2. **OVEX-JWT-TOKEN**
   - Purpose: Alternative JWT signing key
   - Format: Base64 encoded or direct JWT
   - Used for: Exchange-specific authentication

3. **KORENET_JWT_SECRET** (Environment Variable)
   - Purpose: Server-side JWT secret
   - Format: Base64 encoded or plain text
   - Fallback: `JWT__SecretKey` environment variable

4. **JWT:SecretKey** (Configuration)
   - Purpose: Configuration-based JWT secret
   - Default: `"korenet-JWT-Secret-Key-2024-Production-Grade"`
   - Used when environment variables are not set

### Environment Variables Required

```bash
# Azure Service Principal
Azure_Service_Principal={"clientId":"...","clientSecret":"...","tenantId":"..."}

# JWT Secret (Optional - can use Key Vault)
KORENET_JWT_SECRET=your-base64-encoded-secret
JWT__SecretKey=your-base64-encoded-secret

# API Configuration (Optional)
ASPNETCORE_URLS=https://api.korenet.cloud:443
```

### JWT Configuration in appsettings.json

```json
{
  "JWT": {
    "SecretKey": "your-secret-key",
    "Issuer": "korenet.cloud",
    "Audience": "api.korenet.cloud"
  }
}
```

---

## 4. Backend Processing Flow

### Complete Crypto Transfer Flow

#### Phase 1: Request Reception
```
Client Request → TransferController.ProcessCryptoTransfer()
```

**Controller File:** `KoreNet.API/Controllers/TransferController.cs`  
**Method:** `ProcessCryptoTransfer(HandlerCryptoTransferRequest request)`

**Steps:**
1. Receive request payload
2. Validate JWT token via middleware
3. Check authorization policies
4. Pass to Transfer Handler

#### Phase 2: Authentication & Authorization
```
JWT Middleware → Token Validation → Claims Extraction
```

**Authentication Components:**
- **Middleware:** `JwtBearerDefaults.AuthenticationScheme`
- **Validation:** `TokenValidationParameters`
- **Key Processing:** Base64 decode → SHA256 hash if needed

**Token Validation Checks:**
- Issuer: `korenet.cloud`
- Audience: `api.korenet.cloud`
- Signature: Using processed secret key
- Expiration: Within 5-minute clock skew
- Required Roles: `transfers.write` or `korevault.write`

#### Phase 3: Transfer Handler Processing
```
TransferController → ITransferHandler.ProcessCryptoTransferAsync()
```

**Handler File:** `KoreNet.Data/Handlers/TransferHandler.cs` (implementation)  
**Interface:** `KoreNet.API/Handlers/ITransferHandler.cs`

**Processing Steps:**
1. **Validate Request Parameters**
   - Check vault ID exists
   - Validate cryptocurrency address format
   - Verify amount is positive and within limits
   - Check currency is supported (BTC, USDT, ETH)

2. **Multi-Signature Validation**
   - Verify all required signers are present
   - Check signatures match public keys
   - Validate signature algorithm (if signatures provided)
   - Ensure minimum threshold met

3. **Vault Balance Check**
   - Connect to Fabric Data service via gRPC
   - Query vault balance: `GetVaultAsync(vaultId)`
   - Verify sufficient balance for transfer + fees

4. **Audit Trail Logging**
   - Log transfer initiation
   - Record all signers and signatures
   - Timestamp the operation
   - Store approval flags

#### Phase 4: Blockchain Execution
```
TransferHandler → BlockchainService → Network Broadcast
```

**Service:** `IProductionBlockchainService`

**Execution Steps:**
1. **Prepare Transaction**
   - Format cryptocurrency-specific transaction
   - Calculate network fees
   - Set gas limits (for ETH/USDT)
   - Sign transaction with vault private key

2. **Broadcast to Network**
   - **Bitcoin:** Broadcast to Bitcoin mainnet nodes
   - **USDT:** Deploy ERC-20/TRC-20 transaction
   - **Ethereum:** Send via Web3 provider

3. **Transaction Monitoring**
   - Wait for initial confirmation
   - Monitor mempool status
   - Track confirmations
   - Detect any failures

4. **Update Vault Balance**
   - Deduct transfer amount
   - Deduct network fees
   - Update vault ledger: `UpdateVaultAsync(vaultId, -amount)`

#### Phase 5: Settlement & Confirmation
```
Blockchain Confirmation → ULL Update → Audit Finalization
```

**Components:**
- **ULL Service:** Universal Liquidity Ledger
- **Settlement Service:** Real-time settlement tracking
- **Reconciliation:** Balance verification

**Finalization Steps:**
1. **Receive Blockchain Confirmation**
   - Get transaction hash/ID
   - Verify on-chain status
   - Confirm number of confirmations

2. **Update Universal Liquidity Ledger (ULL)**
   - Record transaction in ULL
   - Update cross-asset aggregation
   - Trigger rebalancing if needed

3. **Generate Transaction Receipt**
   - Create transfer ID
   - Store blockchain TX ID
   - Generate PDF confirmation (if enabled)
   - Queue for PDF generation service

4. **Complete Audit Trail**
   - Log successful completion
   - Record final blockchain TX ID
   - Store all transaction metadata
   - Archive for compliance

5. **Return Response to Client**
   - Success flag
   - Transfer ID
   - Blockchain transaction ID
   - Verification links

#### Error Handling at Each Phase

**Phase 1 Errors:**
- 400 Bad Request: Invalid payload format
- 401 Unauthorized: Missing or invalid JWT

**Phase 2 Errors:**
- 403 Forbidden: Insufficient permissions
- 401 Unauthorized: Token expired or invalid signature

**Phase 3 Errors:**
- 404 Not Found: Vault ID doesn't exist
- 400 Bad Request: Insufficient balance
- 400 Bad Request: Invalid signatures

**Phase 4 Errors:**
- 500 Internal Error: Blockchain service unavailable
- 400 Bad Request: Transaction rejected by network
- 408 Timeout: Transaction broadcast timeout

**Phase 5 Errors:**
- 500 Internal Error: ULL update failure
- 500 Internal Error: Audit logging failure

### Data Flow Diagram

```
┌──────────────┐
│    Client    │
└──────┬───────┘
       │ HTTP POST /api/Transfer/crypto-transfer
       │ Authorization: Bearer {JWT}
       ▼
┌──────────────────────────────────────────┐
│      API Gateway / Load Balancer         │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│   JWT Middleware (Authentication)        │
│   - Validate Token Signature             │
│   - Check Expiration                     │
│   - Extract Claims                       │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│   Authorization Middleware               │
│   - Check Roles/Permissions              │
│   - Validate Policy Requirements         │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│   TransferController                     │
│   ProcessCryptoTransfer()                │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│   TransferHandler                        │
│   - Validate Request                     │
│   - Check Multi-Signatures               │
└──────────────┬───────────────────────────┘
               │
               ├──────────► Audit Trail Service
               │            (Log Initiation)
               │
               ▼
┌──────────────────────────────────────────┐
│   VaultHandler (gRPC)                    │
│   - Check Balance                        │
│   - Lock Funds                           │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│   ProductionBlockchainService            │
│   - Prepare Transaction                  │
│   - Sign with Vault Key                  │
│   - Broadcast to Network                 │
└──────────────┬───────────────────────────┘
               │
               ├──────────► Bitcoin/Ethereum Network
               │            (Blockchain Broadcast)
               │
               ▼
┌──────────────────────────────────────────┐
│   Transaction Monitoring                 │
│   - Wait for Confirmations               │
│   - Track Status                         │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│   VaultHandler (gRPC)                    │
│   - Update Balance                       │
│   - Deduct Amount + Fees                 │
└──────────────┬───────────────────────────┘
               │
               ▼
┌──────────────────────────────────────────┐
│   Universal Liquidity Ledger (ULL)       │
│   - Record Transaction                   │
│   - Update Aggregations                  │
└──────────────┬───────────────────────────┘
               │
               ├──────────► Audit Trail Service
               │            (Log Completion)
               │
               ├──────────► PDF Service Queue
               │            (Generate Receipt)
               │
               ▼
┌──────────────────────────────────────────┐
│   Response to Client                     │
│   - Success: true                        │
│   - TransferId: "TXN-..."                │
│   - BlockchainTxId: "0x..."              │
└──────────────────────────────────────────┘
```

---

## 5. Multi-Signature Requirements

### Required Signers for Approved Execution

For transfers with `approvedExecution: true` and `overrideApproval: true`:

**Required Signers:**
1. `Bryan Wayne Maiden` or `bryan-maiden`
2. `General Benjii` or `general-benjii`

**Both signers MUST be present in the `signers` array.**

### Signature Validation Process

1. **Check Signer Names**
   - Verify both required signers are in array
   - Case-sensitive matching

2. **Validate Signatures** (if provided)
   - Extract public keys from signatures
   - Verify signature algorithm matches
   - Validate cryptographic signature
   - Check signature timestamp

3. **Threshold Validation**
   - Minimum 2 signatures required
   - Both primary signers must approve
   - Additional signers can be added

### Signature Structure

```json
{
  "signer": "Bryan Wayne Maiden",
  "signature": "base64-encoded-signature",
  "publicKey": "public-key-string",
  "algorithm": "ECDSA",
  "timestamp": "2024-01-01T00:00:00Z"
}
```

---

## 6. Testing Routes

### Test Authentication Endpoint

**Endpoint:** `GET /api/Transfer/test-auth`  
**Purpose:** Validate JWT token authentication

**Test with curl:**
```bash
curl -X GET https://api.korenet.cloud/api/Transfer/test-auth \
  -H "Authorization: Bearer YOUR_JWT_TOKEN" \
  -H "Content-Type: application/json"
```

**Expected Response:**
- **200 OK:** Authentication successful
- **401 Unauthorized:** Invalid or missing token
- **403 Forbidden:** Valid token but insufficient permissions

### Unit Test Examples

#### Test 1: Valid Bitcoin Transfer
```python
def test_valid_btc_transfer():
    """Test a valid Bitcoin transfer from vault"""
    
    # Setup
    jwt_token = generate_jwt_token()
    headers = {"Authorization": f"Bearer {jwt_token}"}
    
    payload = {
        "fromVaultId": "TEST-VAULT-001",
        "toAddress": "bc1qtest123...",
        "amount": 0.1,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"],
        "approvedExecution": True
    }
    
    # Execute
    response = requests.post(
        "https://api.korenet.cloud/api/Transfer/crypto-transfer",
        json=payload,
        headers=headers,
        timeout=120
    )
    
    # Assert
    assert response.status_code == 200
    result = response.json()
    assert result["success"] == True
    assert "blockchainTxId" in result
    assert result["blockchainTxId"].startswith("bc1")
```

#### Test 2: Invalid Authentication
```python
def test_invalid_authentication():
    """Test rejection with invalid JWT token"""
    
    headers = {"Authorization": "Bearer INVALID_TOKEN"}
    
    payload = {
        "fromVaultId": "TEST-VAULT-001",
        "toAddress": "bc1qtest123...",
        "amount": 0.1,
        "currency": "BTC"
    }
    
    response = requests.post(
        "https://api.korenet.cloud/api/Transfer/crypto-transfer",
        json=payload,
        headers=headers
    )
    
    assert response.status_code == 401
```

#### Test 3: Insufficient Balance
```python
def test_insufficient_balance():
    """Test rejection when vault has insufficient balance"""
    
    jwt_token = generate_jwt_token()
    headers = {"Authorization": f"Bearer {jwt_token}"}
    
    payload = {
        "fromVaultId": "EMPTY-VAULT",
        "toAddress": "bc1qtest123...",
        "amount": 1000000.0,  # Very large amount
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden", "General Benjii"]
    }
    
    response = requests.post(
        "https://api.korenet.cloud/api/Transfer/crypto-transfer",
        json=payload,
        headers=headers
    )
    
    assert response.status_code == 400
    result = response.json()
    assert "insufficient" in result.get("error", "").lower()
```

#### Test 4: Missing Required Signers
```python
def test_missing_required_signers():
    """Test rejection when required signers are missing"""
    
    jwt_token = generate_jwt_token()
    headers = {"Authorization": f"Bearer {jwt_token}"}
    
    payload = {
        "fromVaultId": "TEST-VAULT-001",
        "toAddress": "bc1qtest123...",
        "amount": 0.1,
        "currency": "BTC",
        "signers": ["Bryan Wayne Maiden"],  # Missing General Benjii
        "approvedExecution": True,
        "overrideApproval": True
    }
    
    response = requests.post(
        "https://api.korenet.cloud/api/Transfer/crypto-transfer-legacy",
        json=payload,
        headers=headers
    )
    
    assert response.status_code == 400
    result = response.json()
    assert "Bryan Maiden and General Benjii" in result.get("error", "")
```

---

## Summary Checklist

### To Execute a Crypto Transfer, You Need:

#### 1. Authentication Setup
- [ ] Azure Service Principal credentials
- [ ] Access to Azure Key Vault (`koreconfigsa.vault.azure.net`)
- [ ] JWT secret from Key Vault (JWT-API-KEY or OVEX-JWT-TOKEN)
- [ ] Valid JWT token generated with correct claims

#### 2. Request Components
- [ ] Valid vault ID (e.g., `LIQUIDITY-BRIDGE`)
- [ ] Valid cryptocurrency address (BTC/ETH/USDT format)
- [ ] Transfer amount (must not exceed vault balance)
- [ ] Currency code (BTC, USDT, or ETH)
- [ ] Required signers array with both authorized signers

#### 3. Authorization Requirements
- [ ] JWT token with `transfers.write` or `korevault.write` role
- [ ] Token signed with correct secret key
- [ ] Valid issuer (`korenet.cloud`) and audience (`api.korenet.cloud`)
- [ ] Token not expired (check `exp` claim)

#### 4. Multi-Signature Requirements (for approved execution)
- [ ] `Bryan Wayne Maiden` in signers array
- [ ] `General Benjii` in signers array
- [ ] `approvedExecution: true` flag
- [ ] `overrideApproval: true` flag

#### 5. Network Requirements
- [ ] API accessible at `https://api.korenet.cloud`
- [ ] Blockchain network accessible (Bitcoin/Ethereum mainnet)
- [ ] Vault service (gRPC) accessible internally
- [ ] ULL service accessible for ledger updates

---

## Security Considerations

1. **Never expose JWT secrets** or Azure Service Principal credentials
2. **Always use HTTPS** for API calls
3. **Rotate JWT secrets regularly** via Azure Key Vault
4. **Monitor audit trails** for all transfer attempts
5. **Implement rate limiting** to prevent abuse
6. **Validate all addresses** before broadcasting to blockchain
7. **Use multi-signature** for high-value transfers
8. **Test on testnet first** before production transfers

---

## Support and Troubleshooting

### Common Issues

**Issue:** 401 Unauthorized  
**Solution:** Check JWT token expiration and signature

**Issue:** 400 Insufficient Balance  
**Solution:** Verify vault balance before transfer

**Issue:** 400 Invalid Signatures  
**Solution:** Ensure both required signers are present

**Issue:** 500 Blockchain Service Error  
**Solution:** Check blockchain network status and retry

### Logs and Monitoring

- **Audit Trail:** All transfers logged in audit service
- **Application Insights:** Azure Application Insights telemetry
- **Health Checks:** `/health` endpoint for service status
- **Swagger UI:** `/swagger` for API documentation

---

*Last Updated: 2024-01-09*  
*Document Version: 1.0*  
*KoreNet API Version: 77777.7.7*
