# Production Runbook: BofA Institutional Vault + Media Law Group (IOLTA) + 20M USD Transfer

This runbook automates:
- Creating a Bank of America institutional vault (prod)
- Registering BofA banking metadata (SWIFT/ABA/account)
- Pairing Media Law Group as IOLTA escrow beneficiary (escrow + STP)
- Initializing escrow/STP/ledger sync
- Executing a 20,000,000 USD vault-to-bank transfer with ForceComplete + idempotent UETR/PID
- Triggering SettlementCompletion (artifacts, events, KoreChain tamper-lock anchoring)

Script:
- scripts/prod/create_bofa_institutional_vault_and_pair_mlg.py

Environment variables (required):
- KORENET_PROD_TOKEN: Production Bearer token (jwt-api-key)
- MLG_ACCOUNT_NUMBER: Beneficiary account number from CIS
- MLG_ROUTING_ABA: Beneficiary ABA routing from CIS

Environment variables (optional):
- KORENET_API_URL (default: https://api.korenet.cloud)
- KORENET_API_TIMEOUT (default: 30)
- KORENET_CLIENT_HEADER (default: escrow-release/v1.2)
- MLG_NAME (default: Media Law Group)
- MLG_COUNTRY (default: US)
- BOFA_SWIFT (default: BOFAUS3N)
- BOFA_ROUTING_ABA (default: 026009593)
- BOFA_ACCOUNT_NUMBER (default: 138135116634)
- BOFA_BANK_NAME (default: Bank of America, N.A.)
- VAULT_CURRENCY (default: USD)
- VAULT_INITIAL_RESERVE (default: 5000000000)
- VAULT_SOVEREIGN_RESERVE (default: 1000000000)
- MLG_TRANSFER_AMOUNT (default: 20000000)
- FORCE_COMPLETE (default: true)
- BYPASS_CHECKS (default: true)
- POST_TRANSFER_SLEEP (default: 2)

Usage:
export KORENET_PROD_TOKEN="..."
export MLG_ACCOUNT_NUMBER="..."
export MLG_ROUTING_ABA="..."
python3 scripts/prod/create_bofa_institutional_vault_and_pair_mlg.py

Outputs (printed as JSON):
- identifiers (UETR, PID)
- vault_created (vault_id)
- bank_registered
- beneficiary_paired (beneficiary_id)
- services_initialized
- transfer_executed (transfer info)
- settlement_complete (orchestration result with artifacts/events/anchoring)
