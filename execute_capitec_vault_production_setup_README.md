# Capitec Vault Production Setup Script

This script configures comprehensive vault operations including card pairing, vault renaming, and account merging for Capitec, Investec, and FNB accounts.

## Required Environment Variables

### Authentication
- `KORENET_PROD_TOKEN`: JWT token for KoreNet API authentication

### API Configuration
- `KORENET_API_URL`: KoreNet API base URL (default: https://api.korenet.cloud)
- `CONTROL_CENTER_URL`: Control Center URL (default: https://control-center.korenet.cloud)

### Vault Configuration
- `VAULT_ID`: Vault identifier to configure (required)
- `NEW_VAULT_NAME`: New name for the vault (required)

### Card Configuration
- `CARD_NUMBER`: Card number to pair (required)
- `CARD_EXPIRY`: Card expiry date in MM/YY format (required)
- `CARD_CVV`: Card CVV code (required)
- `CARDHOLDER_NAME`: Name on the card (required)
- `SAVINGS_ACCOUNT`: Associated savings account number (required)

### Capitec Account Configuration
- `CAPITEC_ACCOUNT_NUMBER`: Capitec account number (required)
- `CAPITEC_ACCOUNT_HOLDER`: Capitec account holder name (required)
- `CAPITEC_BRANCH_CODE`: Capitec branch code (required)
- `CAPITEC_SWIFT_CODE`: Capitec SWIFT code (required)
- `CAPITEC_BANK_NAME`: Bank name (default: "Capitec Bank")
- `CAPITEC_ACCOUNT_TYPE`: Account type (default: "Business Current Account")

### Investec Account Configuration
- `INVESTEC_ACCOUNT_NUMBER`: Investec account number (required)
- `INVESTEC_ACCOUNT_HOLDER`: Investec account holder name (required)
- `INVESTEC_SWIFT_CODE`: Investec SWIFT code (required)
- `INVESTEC_VAULT_ID`: Investec vault identifier (required)
- `INVESTEC_BANK_NAME`: Bank name (default: "Investec Bank Limited")

### FNB Account Configuration
- `FNB_ACCOUNT_NUMBER`: FNB account number (required)
- `FNB_ACCOUNT_HOLDER`: FNB account holder name (required)
- `FNB_BRANCH_CODE`: FNB branch code (required)
- `FNB_SWIFT_CODE`: FNB SWIFT code (required)
- `FNB_VAULT_ID`: FNB vault identifier (required)
- `FNB_BANK_NAME`: Bank name (default: "First National Bank")

## Usage

### Set Environment Variables
```bash
export KORENET_PROD_TOKEN="your_jwt_token"
export VAULT_ID="your_vault_id"
export NEW_VAULT_NAME="new_name"
export CARD_NUMBER="your_card_number"
export CARD_EXPIRY="MM/YY"
export CARD_CVV="cvv"
export CARDHOLDER_NAME="Name on Card"
export SAVINGS_ACCOUNT="account_number"

# Capitec configuration
export CAPITEC_ACCOUNT_NUMBER="account_number"
export CAPITEC_ACCOUNT_HOLDER="holder_name"
export CAPITEC_BRANCH_CODE="branch_code"
export CAPITEC_SWIFT_CODE="swift_code"

# Investec configuration
export INVESTEC_ACCOUNT_NUMBER="account_number"
export INVESTEC_ACCOUNT_HOLDER="holder_name"
export INVESTEC_SWIFT_CODE="swift_code"
export INVESTEC_VAULT_ID="vault_id"

# FNB configuration
export FNB_ACCOUNT_NUMBER="account_number"
export FNB_ACCOUNT_HOLDER="holder_name"
export FNB_BRANCH_CODE="branch_code"
export FNB_SWIFT_CODE="swift_code"
export FNB_VAULT_ID="vault_id"
```

### Run the Script
```bash
python3 execute_capitec_vault_production_setup.py
```

## Workflow

1. **Release Card Pairings**: Dissolves existing card pairings for the specified card
2. **Update Vault Name**: Renames the vault to the new specified name
3. **Pair Card to Vault**: Pairs the card with the vault, setting vault as primary funding source
4. **Merge Capitec Account**: Merges the Capitec account with the vault
5. **Merge Investec Account**: Merges the Investec account with the Investec vault
6. **Merge FNB Account**: Merges the FNB account with the FNB institutional vault

## Output

The script generates a JSON results file: `capitec_vault_setup_results_{timestamp}.json`

## Error Handling

The script includes comprehensive error handling and will:
- Continue with warnings if pairing release fails
- Stop if critical operations (vault rename, card pairing) fail
- Provide detailed error messages for debugging
