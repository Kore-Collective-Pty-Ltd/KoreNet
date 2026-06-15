# Bitcoin-Bank-Bridge Master Collection

Complete E2E bridge testing suite for KoreNet's Bitcoin-Bank-Bridge infrastructure. This Postman collection provides comprehensive testing for on-chain transactions, off-chain payments, KYC verification, dual validation, audit proof generation, and verification workflows.

## Overview

The Bitcoin-Bank-Bridge Master Collection enables seamless integration testing between blockchain networks (Bitcoin, Ethereum, Tron) and traditional banking systems (SWIFT, SEPA, Fedwire). It includes automated pre-request scripts for generating bridge references, timestamps, transaction IDs (TXID), and unique end-to-end transaction references (UETR).

## Features

- **Automated Field Generation**: Pre-request scripts automatically generate bridge_reference, timestamp, txid, uetr, and KoreID
- **Complete Bridge Workflow**: 5-step workflow covering onchain TX linking, KYC verification, offchain payment mirroring, validation, and audit proof
- **Enhanced Verification Suite**: 4-step verification including TXID↔UETR mapping, comprehensive status checks, settlement finality, and report generation
- **KoreNet Integration**: Direct integration with KoreNet vault creation, bridge transfers, and settlement status queries
- **Comprehensive Test Assertions**: Each endpoint includes detailed test scripts validating response structure, status codes, and business logic
- **Security Features**: Crypto-secure UUID generation, HMAC-SHA256 signatures, and multi-signature validation support

## Collection Structure

### 1. 🔍 Bridge Health & Monitoring
- **Health Check - All Services**: Validates all bridge services are operational

### 2. 🏁 Complete Bridge Workflow
- **Step 1: Bridge Onchain - TX Link**: Links blockchain transaction to bridge reference
- **Step 2: Bridge Identity - Verify KYC**: Validates sender/receiver KYC compliance
- **Step 3: Bridge Offchain - Payment Mirror**: Initiates corresponding banking payment
- **Step 4: Bridge Validation - Confirm Linkage**: Validates dual-rail confirmation
- **Step 5: Bridge Audit - Unified Settlement Proof**: Generates cryptographic audit proof with SHA-256 hash and Merkle root

### 3. ✅ Enhanced Verification Suite
- **Step 1: Confirm TXID ↔ UETR Mapping**: Verifies blockchain-to-banking transaction mapping
- **Step 2: Comprehensive Bridge Status Check**: Retrieves complete bridge workflow status
- **Step 3: Verify Settlement Finality**: Confirms settlement completion with finality time
- **Step 4: Generate Comprehensive Report**: Creates PDF report with traces, compliance, and audit trail

### 4. 🔐 KoreNet Integration Endpoints
- **Create Vault with Bridge Support**: Creates multi-signature vault with bridge capabilities
- **Execute Bridge Transfer**: Initiates bridge transfer with automatic UETR generation
- **Query Settlement Status**: Retrieves real-time settlement status by UETR/TXID

## Installation

### Import into Postman

1. Open Postman Desktop or Web
2. Click **Import** button (top left)
3. Select **File** tab
4. Choose `Bitcoin-Bank-Bridge-Master-Collection.json`
5. Click **Import**

### Configure Environment Variables

Create a new Postman environment with the following variables:

| Variable | Description | Example Value |
|----------|-------------|---------------|
| `base_url` | KoreNet API base URL | `https://api.korenet.cloud/v1` |
| `api_key` | Your KoreNet API key | `your-api-key-here` |
| `sender_account` | Sender account identifier | `KCSA-VAULT-001` |
| `receiver_account` | Receiver account identifier | `METRO-PHILIPPINES-500M-USD` |
| `amount` | Transfer amount | `1000000` |
| `currency` | Currency code | `BTC`, `USD`, `EUR` |
| `sender_kyc_ref` | Sender KYC reference | `KYC-SENDER-001` |
| `receiver_kyc_ref` | Receiver KYC reference | `KYC-RECEIVER-001` |
| `block_confirmations` | Required confirmations | `6` |
| `bank_status` | Banking system status | `confirmed` |
| `vault_name` | Vault name for creation | `Bridge-Test-Vault` |
| `initial_balance` | Initial vault balance | `100000` |
| `signer1` | First authorized signer | `bryan-maiden` |
| `signer2` | Second authorized signer | `general-benjii` |
| `signer3` | Third authorized signer | `system-authority` |
| `from_vault_id` | Source vault ID | `550e8400-e29b-41d4-a716-446655440000` |
| `to_address` | Destination address | `bc1qxy2kgdygjrsqtzq2n0yrf2493p83kkfjhx0wlh` |
| `chain` | Blockchain network | `BTC`, `ETH`, `TRON` |

## Usage

### Running the Complete Workflow

1. **Set Environment**: Select your configured environment in Postman
2. **Run Collection**: Click **Run** button or use Collection Runner
3. **Monitor Progress**: Watch console logs for generated IDs and status updates
4. **Review Results**: Check test results and response data

### Pre-Request Script Behavior

The collection-level pre-request script automatically generates:

```javascript
// Bridge Reference (UUID v4)
bridge_reference: "BRIDGE-xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx"

// Timestamp (ISO 8601)
timestamp: "2025-10-22T08:00:00.000Z"

// Request ID
request_id: "REQ-1729584000000"

// Transaction ID (mock for testing)
txid: "mock_tx_a1b2c3d4e5f6g7h8"

// UETR (UUID v4)
uetr: "xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx"

// KoreID (34-character format)
kore_id: "22102501/a1b2c3d4-e5f6-g7h8-i9j0-k1l2m3n4o5p6q7r8s9t0"
```

These values are automatically set in environment variables and reused across all requests in the workflow.

### Test Assertions

Each endpoint includes comprehensive test assertions:

- **Status Code Validation**: Ensures 200 OK responses
- **Response Structure Validation**: Verifies required fields exist
- **Business Logic Validation**: Checks status values, thresholds, and relationships
- **Data Consistency**: Validates IDs match across workflow steps
- **Performance Checks**: Monitors response times

### Example: Running Bridge Workflow

```bash
# Step 1: Health Check
GET {{base_url}}/system/health

# Step 2: Link Onchain Transaction
POST {{base_url}}/bridge/onchain/tx
{
  "txid": "{{txid}}",
  "sender_account": "{{sender_account}}",
  "receiver_account": "{{receiver_account}}",
  "amount": "{{amount}}",
  "currency": "{{currency}}",
  "bridge_reference": "{{bridge_reference}}",
  "kore_id": "{{kore_id}}",
  "timestamp": "{{timestamp}}"
}

# Step 3: Verify KYC
POST {{base_url}}/bridge/identity/verify
{
  "sender_kyc_ref": "{{sender_kyc_ref}}",
  "receiver_kyc_ref": "{{receiver_kyc_ref}}",
  "bridge_reference": "{{bridge_reference}}",
  "txid": "{{txid}}",
  "kore_id": "{{kore_id}}",
  "timestamp": "{{timestamp}}"
}

# Step 4: Initiate Offchain Payment
POST {{base_url}}/bridge/offchain/payment
{
  "txid": "{{txid}}",
  "uetr": "{{uetr}}",
  "amount": "{{amount}}",
  "currency": "{{currency}}",
  "bridge_reference": "{{bridge_reference}}",
  "kore_id": "{{kore_id}}",
  "kyc_status": "{{kyc_status}}",
  "timestamp": "{{timestamp}}"
}

# Step 5: Validate Linkage
POST {{base_url}}/bridge/validation/confirm
{
  "txid": "{{txid}}",
  "uetr": "{{uetr}}",
  "block_confirmations": "{{block_confirmations}}",
  "bank_status": "{{bank_status}}",
  "bridge_reference": "{{bridge_reference}}",
  "kore_id": "{{kore_id}}",
  "onchain_status": "{{onchain_status}}",
  "payment_status": "{{payment_status}}"
}

# Step 6: Generate Audit Proof
POST {{base_url}}/bridge/audit/proof
{
  "txid": "{{txid}}",
  "uetr": "{{uetr}}",
  "amount": "{{amount}}",
  "currency": "{{currency}}",
  "timestamp": "{{timestamp}}",
  "bridge_reference": "{{bridge_reference}}",
  "kore_id": "{{kore_id}}",
  "onchain_status": "{{onchain_status}}",
  "payment_status": "{{payment_status}}",
  "validation_state": "{{validation_status}}"
}
```

## KoreID Format

The collection automatically generates KoreIDs in the standard 34-character format:

```
Format: DDMMYY##/########-####-####-####-########################
Example: 221025/01/a1b2c3d4-e5f6-g7h8-i9j0-k1l2m3n4o5p6q7r8s9t0

Components:
- DDMMYY: Date (day, month, year)
- ##: Type code (01 for transactions)
- ########-####-####-####-########################: Unique identifier segments
```

KoreIDs are included in all bridge operations for compliance tracking and audit trails.

## Response Examples

### Successful Bridge Onchain Response
```json
{
  "bridge_reference": "BRIDGE-550e8400-e29b-41d4-a716-446655440000",
  "status": "confirmed",
  "txid": "mock_tx_a1b2c3d4e5f6g7h8",
  "kore_id": "221025/01/a1b2c3d4-e5f6-g7h8-i9j0-k1l2m3n4o5p6q7r8s9t0",
  "confirmations": 6,
  "timestamp": "2025-10-22T08:00:00.000Z"
}
```

### Successful Audit Proof Response
```json
{
  "audit_hash": "a1b2c3d4e5f6g7h8i9j0k1l2m3n4o5p6q7r8s9t0u1v2w3x4y5z6a7b8c9d0e1f2",
  "proof_state": "confirmed_both",
  "merkle_root": "f2e1d0c9b8a7z6y5x4w3v2u1t0s9r8q7p6o5n4m3l2k1j0i9h8g7f6e5d4c3b2a1",
  "bridge_reference": "BRIDGE-550e8400-e29b-41d4-a716-446655440000",
  "timestamp": "2025-10-22T08:05:00.000Z"
}
```

## Troubleshooting

### Common Issues

**Issue**: `401 Unauthorized`
- **Solution**: Verify `api_key` is set correctly in environment variables

**Issue**: `404 Not Found`
- **Solution**: Check `base_url` points to correct KoreNet API endpoint (`https://api.korenet.cloud/v1`)

**Issue**: `TXID ↔ UETR mapping not found`
- **Solution**: Ensure complete bridge workflow was executed before verification steps

**Issue**: `Multi-signature validation failed`
- **Solution**: Verify all required signers are authorized for the vault

**Issue**: `KYC verification pending`
- **Solution**: Complete KYC verification process before proceeding to offchain payment

### Debug Mode

Enable Postman Console (View → Show Postman Console) to see detailed logs:
- Generated IDs (bridge_reference, txid, uetr, kore_id)
- Request/response headers
- Test assertion results
- Workflow state transitions

## Integration with KoreNet

This collection integrates with the following KoreNet modules:

- **KoreNet.API**: Main API gateway (port 8080)
- **KoreBridge.Module**: Cross-chain bridge operations
- **KoreSettlement.Module**: Real-time settlement processing
- **KoreVault.Master**: Vault management with multi-signature support
- **KoreGuard.Module**: AI fraud detection and compliance
- **KoreID.Module**: Identity and KoreID generation
- **Fabric.Data**: Data persistence layer (gRPC)

## Security Considerations

- **API Keys**: Store API keys securely in Postman environment variables (marked as secret)
- **Multi-Signature**: Bridge transfers require multiple authorized signers
- **Compliance**: All transfers undergo KYC/AML validation
- **Audit Trail**: Complete audit trail with SHA-256 hashes and Merkle proofs
- **LICK Authentication**: Inter-service authentication using HMAC-SHA256 signatures
- **Zero Trust**: All requests validated through ZeroTrustMiddleware

## Advanced Features

### Custom Pre-Request Scripts

You can customize the pre-request script to:
- Use real blockchain TXIDs instead of mock values
- Integrate with external KYC providers
- Add custom validation logic
- Implement retry mechanisms

### Automated Testing

Use Newman (Postman CLI) for automated testing:

```bash
# Install Newman
npm install -g newman

# Run collection
newman run Bitcoin-Bank-Bridge-Master-Collection.json \
  --environment production.postman_environment.json \
  --reporters cli,json \
  --reporter-json-export results.json

# Run with specific iterations
newman run Bitcoin-Bank-Bridge-Master-Collection.json \
  --environment production.postman_environment.json \
  --iteration-count 10
```

### CI/CD Integration

Integrate with GitHub Actions:

```yaml
name: Bridge API Tests
on: [push, pull_request]
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v2
      - name: Install Newman
        run: npm install -g newman
      - name: Run Postman Collection
        run: |
          newman run postman-collections/Bitcoin-Bank-Bridge-Master-Collection.json \
            --environment production.postman_environment.json \
            --reporters cli,junit \
            --reporter-junit-export results.xml
      - name: Publish Test Results
        uses: EnricoMi/publish-unit-test-result-action@v1
        with:
          files: results.xml
```

## Support

For issues, questions, or feature requests:
- **Documentation**: https://docs.korenet.cloud
- **API Reference**: https://api.korenet.cloud/swagger
- **GitHub**: https://github.com/Kore-Collective-Pty-Ltd/KoreNet
- **Email**: bryan@korechain.cloud

## Version History

- **v2.0.1** (2025-10-22): Initial release with complete bridge workflow, enhanced verification suite, and KoreNet integration
- Includes automated field generation, comprehensive test assertions, and security features

## License

Copyright © 2025 Kore Collective Pty Ltd. All rights reserved.
