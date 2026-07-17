# KoreNet Universal Settlement Transfer Execution

This directory contains the Node.js execution script for KoreNet Universal Settlement transfers.

## Installation

```bash
npm install
```

## Usage

### Mock Mode (Safe Testing)

```bash
node execute-transfer.js universal_settlement_gowthega_galaxy.json mock
```

Or using npm script:
```bash
npm run transfer:mock
```

### Live Mode (Real Transfer Execution)

```bash
KORENET_API_URL="https://api.korenet.cloud/api/pacs/webhook" \
ALCHEMY_API_KEY="DbrHvHiShGiFUKVMdR48X" \
node execute-transfer.js universal_settlement_gowthega_galaxy.json live
```

Or using npm script:
```bash
npm run transfer:live
```

## Environment Variables

- `KORENET_API_URL` - KoreNet API endpoint (default: `https://api.korenet.cloud/api/pacs/webhook`)
- `ALCHEMY_API_KEY` - Alchemy API key for blockchain settlement (default: reads from JSON)

## Transfer Flow

1. **Load** - Reads UniversalSettlement JSON file
2. **Validate** - Displays transfer summary and beneficiary details
3. **Execute** - Sends PACS.008 payload to KoreNet API
4. **Retry** - Automatically retries up to 3 times on failure
5. **Confirm** - Displays API response and completion status

## Example: GowTheGa Galaxy 1B USD Transfer

```bash
node execute-transfer.js universal_settlement_gowthega_galaxy.json live
```

This will execute the 1 billion USD transfer to:
- **Beneficiary**: GowTheGa Galaxy International Private Limited
- **Bank**: IDFC FIRST Bank (India)
- **Account**: 10125495634
- **SWIFT**: IDFBINBBMUM
- **IFSC**: IDFB0080157
- **Blockchain**: Ethereum Mainnet (via Alchemy)

## Features

- ✅ Mock mode for safe testing
- ✅ Live mode with KoreNet API integration
- ✅ Automatic retry logic (3 attempts)
- ✅ Alchemy blockchain settlement support
- ✅ PACS.008 ISO 20022 compliance
- ✅ Comprehensive error handling
- ✅ Detailed transfer logging

## Output

The script displays:
- Transaction metadata (ID, timestamp, amount)
- Originator details
- Beneficiary details (including IFSC/SWIFT for Indian banks)
- Execution layer configuration (blockchain network, provider, endpoint)
- API response and confirmation

## Integration with KoreNet Workflow

This script integrates with the existing KoreNet infrastructure:
- Uses PACS.008 webhook endpoint for settlement execution
- Supports Alchemy Ethereum Mainnet for blockchain anchoring
- Compatible with comprehensive KIP report generation
- Works alongside vault release and ULL sync workflows
