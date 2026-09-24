# Production Blockchain Integration Guide

## Overview

The KoreNet system now supports production blockchain transactions for:
- **Tron USDT transfers** to wallet `TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg`
- **ERC20 transfers** via OVEX exchange

## Configuration

### Required API Keys

Add the following to your `appsettings.json` or environment variables:

```json
{
  "Blockchain": {
    "Tron": {
      "ApiKey": "YOUR_TRON_API_KEY",
      "WalletAddress": "YOUR_TRON_WALLET_ADDRESS",
      "PrivateKey": "YOUR_TRON_PRIVATE_KEY"
    },
    "Ovex": {
      "ApiKey": "YOUR_OVEX_API_KEY",
      "Secret": "YOUR_OVEX_SECRET"
    }
  }
}
```

### API Key Sources

1. **Tron API Key**: Get from [TronGrid](https://www.trongrid.io/)
2. **OVEX API Credentials**: Get from [OVEX Exchange](https://www.ovex.io/)

## Usage

### Approved Execution with Signatures

The system maintains the existing signature override mechanism:
- Requires both `bryan-maiden` and `general-benjii` signatures
- Overrides normal approval workflows with authorized signatures
- Generates actual blockchain transactions instead of mock IDs

### Transaction Types

1. **Tron USDT**: Addresses starting with 'T' (e.g., `TGvyfkQvEaXUCA7C8gMT4VShV35zAWkXrg`)
2. **ERC20**: Addresses starting with '0x' and 42 characters long

### Fallback Behavior

- If API keys are missing, the system falls back to mock transactions
- All transactions are logged for audit compliance
- Error handling ensures system stability

## Security

- Private keys are stored in configuration (use secure key management in production)
- All transactions require multi-signature authorization
- Comprehensive audit logging for compliance
- API rate limiting and error handling

## Testing

Use the `execute-production-transfers.py` script to test both Tron and OVEX integrations.

## Monitoring

Check audit logs for:
- `TronProductionTransaction`
- `OvexProductionWithdrawal`
- `ProductionTransactionError`
