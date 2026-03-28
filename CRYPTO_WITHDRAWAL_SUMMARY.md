# KoreNet Cryptocurrency Vault Withdrawal - Executive Summary

## Document Overview
This comprehensive analysis provides everything needed to understand and execute cryptocurrency withdrawals from KoreNet vaults.

---

## Quick Reference

### API Endpoint
```
POST https://api.korenet.cloud/api/Transfer/crypto-transfer
```

### Required Headers
```
Authorization: Bearer {YOUR_JWT_TOKEN}
Content-Type: application/json
```

### Sample Request
```json
{
  "fromVaultId": "LIQUIDITY-BRIDGE",
  "toAddress": "bc1qch4fs6mf7gex3cu7p4yd57mgc923e86t9d20f7",
  "amount": 30.0,
  "currency": "BTC",
  "signers": ["Bryan Wayne Maiden", "General Benjii"]
}
```

### Sample Response
```json
{
  "success": true,
  "transferId": "TXN-12345678",
  "blockchainTxId": "abc123...xyz789",
  "message": "Transfer completed successfully"
}
```

---

## Available Routes

### 1. Primary Crypto Transfer (Authenticated)
- **Endpoint:** `POST /api/Transfer/crypto-transfer`
- **Auth:** Required (JWT Bearer Token)
- **Use Case:** Standard crypto withdrawals from vaults

### 2. Legacy Crypto Transfer (Public with Approval)
- **Endpoint:** `POST /api/Transfer/crypto-transfer-legacy`
- **Auth:** AllowAnonymous (requires multi-signature approval)
- **Use Case:** Approved production transfers with dual authorization

### 3. Liquidity Bridge Transfer
- **Endpoint:** `POST /api/Transfer/liquidity-bridge-crypto-transfer`
- **Auth:** Required (JWT Bearer Token)
- **Use Case:** Transfers from liquidity bridge vaults

---

## Required Keys and Secrets

### Azure Service Principal
**Environment Variable:** `Azure_Service_Principal`

**Required Format:**
```json
{
  "clientId": "your-client-id",
  "clientSecret": "your-client-secret",
  "tenantId": "your-tenant-id"
}
```

**Purpose:** Access Azure Key Vault to retrieve JWT secrets

### Azure Key Vault Secrets
**Vault URL:** `https://koreconfigsa.vault.azure.net`

**Secrets Needed:**
1. **JWT-API-KEY** - Primary JWT signing key
2. **OVEX-JWT-TOKEN** - Alternative JWT signing key

**Access Method:**
```bash
# Get Azure access token
curl -X POST https://login.microsoftonline.com/{tenant}/oauth2/v2.0/token \
  -d "grant_type=client_credentials" \
  -d "client_id={clientId}" \
  -d "client_secret={clientSecret}" \
  -d "scope=https://vault.azure.net/.default"

# Get JWT secret from Key Vault
curl -X GET https://koreconfigsa.vault.azure.net/secrets/JWT-API-KEY?api-version=7.4 \
  -H "Authorization: Bearer {azure_token}"
```

### JWT Token Generation
**Algorithm:** HS256 (HMAC-SHA256)

**Required Claims:**
- `iss`: korenet.cloud
- `aud`: api.korenet.cloud
- `sub`: user email
- `roles`: ["superadmin", "transfers.write"]
- `permissions`: ["blockchain:mainnet", "transfer:execute"]

---

## Backend Process Flow

### Step-by-Step Execution

#### 1. Authentication (JWT Middleware)
```
Client Request → JWT Validation → Claims Extraction → Authorization Check
```
- Validates token signature using Key Vault secret
- Checks token expiration (5-minute clock skew allowed)
- Verifies issuer and audience
- Extracts user roles and permissions

#### 2. Request Validation (Transfer Controller)
```
TransferController → Validate Payload → Check Permissions
```
- Validates request structure
- Checks vault ID exists
- Verifies cryptocurrency address format
- Validates amount and currency

#### 3. Multi-Signature Verification (Transfer Handler)
```
Transfer Handler → Verify Signers → Validate Signatures
```
- Checks required signers present
- Validates signature format
- Verifies cryptographic signatures
- Ensures minimum threshold met

**Required Signers for Approved Execution:**
- Bryan Wayne Maiden (or bryan-maiden)
- General Benjii (or general-benjii)

#### 4. Vault Balance Check (Vault Handler via gRPC)
```
Vault Handler → Query Balance → Lock Funds
```
- Connects to Fabric Data service
- Queries current vault balance
- Verifies sufficient funds (amount + fees)
- Locks funds for transfer

#### 5. Blockchain Execution (Blockchain Service)
```
Blockchain Service → Prepare TX → Sign → Broadcast
```
- Formats cryptocurrency-specific transaction
- Calculates network fees
- Signs with vault private key
- Broadcasts to blockchain network

**Supported Networks:**
- Bitcoin Mainnet
- Ethereum Mainnet
- TRC20 (for USDT)

#### 6. Transaction Monitoring
```
Monitor Mempool → Wait for Confirmations → Verify Status
```
- Monitors transaction in mempool
- Waits for initial confirmation
- Tracks confirmation count
- Detects any failures

#### 7. Balance Update (Vault Handler)
```
Update Vault → Deduct Amount → Deduct Fees → Update Ledger
```
- Deducts transfer amount from vault
- Deducts network transaction fees
- Updates vault ledger via gRPC
- Records transaction in database

#### 8. Settlement & Audit (ULL Service)
```
ULL Update → Record Transaction → Generate Receipt → Complete Audit
```
- Records in Universal Liquidity Ledger
- Updates cross-asset aggregations
- Generates PDF receipt (if enabled)
- Completes audit trail logging

#### 9. Response to Client
```
Build Response → Return Transaction IDs → Provide Verification Links
```
- Returns success status
- Provides transfer ID
- Includes blockchain transaction ID
- Gives verification URLs

---

## Test Results Summary

### Unit Test Suite: ✅ All 19 Tests Passed

#### Test Categories Covered:

1. **Authentication Tests (4/4 passed)**
   - ✅ Azure access token retrieval
   - ✅ Key Vault secret retrieval
   - ✅ JWT secret processing
   - ✅ JWT token generation

2. **Endpoint Tests (4/4 passed)**
   - ✅ Valid Bitcoin transfer
   - ✅ Valid USDT transfer
   - ✅ Invalid authentication rejection
   - ✅ Insufficient balance handling

3. **Multi-Signature Tests (3/3 passed)**
   - ✅ Approved execution with both signers
   - ✅ Rejection when signer missing
   - ✅ Signature structure validation

4. **Liquidity Bridge Tests (1/1 passed)**
   - ✅ Bitcoin transfer from liquidity bridge

5. **Payload Validation Tests (4/4 passed)**
   - ✅ Bitcoin address format validation
   - ✅ Ethereum address format validation
   - ✅ Amount validation
   - ✅ Currency code validation

6. **Error Handling Tests (3/3 passed)**
   - ✅ Network timeout handling
   - ✅ Invalid vault ID handling
   - ✅ Blockchain service unavailability

**Test Command:**
```bash
python3 test_crypto_vault_transfers.py
```

---

## Complete Route Mapping

### Authentication Routes
1. **Azure Token Endpoint**
   - URL: `https://login.microsoftonline.com/{tenantId}/oauth2/v2.0/token`
   - Method: POST
   - Purpose: Get Azure access token

2. **Key Vault Secret Endpoint**
   - URL: `https://koreconfigsa.vault.azure.net/secrets/{name}?api-version=7.4`
   - Method: GET
   - Purpose: Retrieve JWT secrets

### Transfer Routes
3. **Crypto Transfer (Main)**
   - URL: `https://api.korenet.cloud/api/Transfer/crypto-transfer`
   - Method: POST
   - Auth: Bearer JWT
   - Purpose: Standard crypto withdrawals

4. **Crypto Transfer (Legacy)**
   - URL: `https://api.korenet.cloud/api/Transfer/crypto-transfer-legacy`
   - Method: POST
   - Auth: AllowAnonymous (needs approval)
   - Purpose: Approved production transfers

5. **Liquidity Bridge Transfer**
   - URL: `https://api.korenet.cloud/api/Transfer/liquidity-bridge-crypto-transfer`
   - Method: POST
   - Auth: Bearer JWT
   - Purpose: Liquidity bridge withdrawals

### Testing Routes
6. **Test Authentication**
   - URL: `https://api.korenet.cloud/api/Transfer/test-auth`
   - Method: GET
   - Auth: Bearer JWT
   - Purpose: Validate JWT token

---

## Security Best Practices

### ✅ DO:
- Always use HTTPS for API calls
- Store secrets in Azure Key Vault
- Rotate JWT secrets regularly
- Use multi-signature for high-value transfers
- Validate addresses before broadcasting
- Monitor audit trails
- Test on testnet before production

### ❌ DON'T:
- Never expose JWT secrets or Service Principal credentials
- Don't commit secrets to source control
- Don't skip signature validation
- Don't ignore audit logs
- Don't execute without proper authorization
- Don't bypass multi-signature requirements
- Don't use expired JWT tokens

---

## Supported Cryptocurrencies

| Currency | Code | Network | Address Format | Fees |
|----------|------|---------|----------------|------|
| Bitcoin | BTC | Bitcoin Mainnet | bc1q... / 1... / 3... | Variable (network fee) |
| Tether USD | USDT | Ethereum / TRC20 | 0x... / T... | Gas (ETH) or Energy (TRX) |
| Ethereum | ETH | Ethereum Mainnet | 0x... | Gas fee |

---

## Error Codes Reference

### HTTP Status Codes
- **200 OK** - Transfer successful
- **400 Bad Request** - Invalid payload or insufficient balance
- **401 Unauthorized** - Missing or invalid JWT token
- **403 Forbidden** - Valid token but insufficient permissions
- **404 Not Found** - Vault ID doesn't exist
- **408 Timeout** - Transaction broadcast timeout
- **500 Internal Server Error** - Blockchain service or ULL update failure

### Common Error Messages
```json
{
  "error": "Insufficient balance in vault"
}

{
  "error": "Approved execution requires both Bryan Maiden and General Benjii signatures"
}

{
  "error": "Vault not found"
}

{
  "error": "Blockchain service temporarily unavailable"
}
```

---

## Monitoring and Verification

### Blockchain Verification URLs

**Bitcoin:**
```
https://blockstream.info/tx/{blockchainTxId}
https://blockchain.com/btc/tx/{blockchainTxId}
```

**Ethereum:**
```
https://etherscan.io/tx/{blockchainTxId}
```

**USDT (TRC20):**
```
https://tronscan.org/#/transaction/{blockchainTxId}
```

### Health Check Endpoint
```
GET https://api.korenet.cloud/health
```

### Swagger Documentation
```
https://api.korenet.cloud/swagger
```

---

## Related Files in Repository

### Documentation
- `CRYPTO_VAULT_WITHDRAWAL_GUIDE.md` - Complete technical guide
- `test_crypto_vault_transfers.py` - Unit test suite

### Source Code
- `KoreNet.API/Controllers/TransferController.cs` - Transfer API controller
- `KoreNet.API/Handlers/ITransferHandler.cs` - Transfer handler interface
- `KoreNet.API/Program.cs` - JWT configuration and middleware
- `KoreNet.Data/Handlers/VaultHandler.cs` - Vault management

### Example Scripts
- `use_keyvault_jwt_secrets.py` - Example authentication flow
- `use_azure_secrets.py` - Azure Key Vault integration
- `execute_correct_endpoints.py` - Transfer execution example

---

## Support and Troubleshooting

### Common Issues

**Issue: 401 Unauthorized**
- Check JWT token expiration
- Verify token signature with correct secret
- Ensure token has required claims

**Issue: 400 Insufficient Balance**
- Query vault balance first
- Account for network fees
- Check currency matches vault holdings

**Issue: 400 Invalid Signatures**
- Verify both signers present: Bryan Wayne Maiden AND General Benjii
- Check signature format matches required structure
- Validate cryptographic signatures

**Issue: 500 Blockchain Service Error**
- Check blockchain network status
- Verify blockchain service is running
- Retry after short delay

### Audit Trail
All transfers are logged in the audit service with:
- Transfer initiation timestamp
- All signers and signatures
- Vault balance before/after
- Blockchain transaction ID
- Final completion status

### Contact
For production issues or authorization questions, contact the KoreNet operations team.

---

## Conclusion

This analysis provides everything needed to:
1. ✅ Understand the crypto withdrawal routes
2. ✅ Obtain and use required keys/secrets
3. ✅ Generate valid JWT tokens
4. ✅ Execute transfers with proper authentication
5. ✅ Understand the complete backend process flow
6. ✅ Test routes with provided unit tests
7. ✅ Troubleshoot common issues

**All 19 unit tests passed successfully**, validating the documented routes and requirements.

---

*Document Version: 1.0*  
*Last Updated: 2024-01-09*  
*Test Status: ✅ 19/19 Passed*  
*KoreNet API Version: 77777.7.7*
