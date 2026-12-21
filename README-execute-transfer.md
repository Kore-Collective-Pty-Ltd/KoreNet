# Execute Transfer Script

Production-ready Node.js script for executing transfer instructions from UniversalSettlement JSON files.

## Features

- **Mock Mode**: Safe testing without actual API calls
- **Live Mode**: Real payment execution via REST API
- **Retry Logic**: Automatic retry with exponential backoff
- **Detailed Logging**: Comprehensive transfer information display
- **Error Handling**: Robust error management and reporting

## Installation

1. Install the required dependency:

```bash
npm install node-fetch
```

## Usage

### Mock Mode (Default - Safe Testing)

```bash
# Using default mock mode
node execute-transfer.js universal_settlement.json

# Explicitly specify mock mode
node execute-transfer.js universal_settlement.json mock
```

### Live Mode (Real API Execution)

```bash
# Set environment variables and run in live mode
PAYMENT_API_URL="https://your-bank-api.com/payments" \
PAYMENT_API_KEY="super-secret-key" \
node execute-transfer.js universal_settlement.json live
```

On Windows PowerShell:
```powershell
$env:PAYMENT_API_URL="https://your-bank-api.com/payments"
$env:PAYMENT_API_KEY="super-secret-key"
node execute-transfer.js universal_settlement.json live
```

## Environment Variables

- `PAYMENT_API_URL`: The endpoint URL for payment processing
- `PAYMENT_API_KEY`: Authentication key for the payment API

## Expected JSON Structure

The script expects a UniversalSettlement JSON file with the following structure:

```json
{
  "UniversalSettlement": {
    "metadata": {
      "transaction_id": "string",
      "timestamp": "string",
      "currency": "string",
      "amount": "string"
    },
    "originator": {
      "name": "string",
      "account_number": "string",
      "bank": "string",
      "jurisdiction": "string"
    },
    "beneficiary": {
      "name": "string",
      "account_number": "string",
      "bank": "string",
      "branch_code": "string",
      "jurisdiction": "string"
    },
    "purpose": "string",
    "execution_layer": {
      "path": "string"
    }
  }
}
```

## Output

The script provides detailed output including:
- Transfer summary with all parties and amounts
- Execution mode confirmation
- Progress indicators for API calls
- Success/failure status
- API response details (in live mode)

## Error Handling

- **File not found**: Script exits with error message
- **Invalid JSON**: Parser errors are caught and reported
- **API failures**: Automatic retry up to 3 attempts
- **Network issues**: Detailed error logging with retry logic

## Security Notes

- API keys should be stored in environment variables, not hardcoded
- Use HTTPS endpoints for live payment processing
- Validate all input data before processing
- Log all transactions for audit purposes