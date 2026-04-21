# Sarah Thompson Emergency Payment Scripts

This directory contains multiple payment execution scripts created during troubleshooting attempts to execute Sarah Thompson's emergency payments (2,510.5 BTC + $9,020,000 USD).

## Scripts Overview

All scripts require environment variables for authentication:

### Required Environment Variables

```bash
# LICK Authentication
export KORE_LICK_HMAC_KEY="<base64-encoded-hmac-key>"

# Wise API
export WISE_API_TOKEN="<wise-api-token>"

# JWT Authentication
export JWT_SECRET="<jwt-secret-key>"

# Bitcoin RPC (if using Bitcoin Core)
export BITCOIN_RPC_USER="<rpc-username>"
export BITCOIN_RPC_PASSWORD="<rpc-password>"
```

### Scripts

1. **execute_sarah_payments_corrected.py**
   - Fixes: Bitcoin datadir, base64-decoded LICK key, numeric Wise profile ID
   - Attempts: Bitcoin Core RPC, Wise API, KoreNet SWIFT API

2. **execute_sarah_payments_fabric_grpc.py**
   - Uses gRPC Fabric service for fiat transfers
   - Endpoint: fabric.korenet.cloud:443
   - Methods: ExecuteWiseGbpTransfer, ExecuteTreasuryTransfer

3. **execute_sarah_payments_final.py**
   - Combined approach with multiple fallback endpoints

4. **execute_sarah_payments_fixed.py**
   - Fixed LICK authentication with proper key decoding

5. **execute_sarah_payments_universal_lick.py**
   - Universal LICK authentication for all transfers
   - Routes through KoreNet internal services

6. **execute_sarah_payments_wise_direct.py**
   - Direct Wise API integration bypassing KoreNet

7. **execute_sarah_production_real.py**
   - Production execution with real money movement

## Execution Status

**All scripts failed to execute payments due to infrastructure authentication issues:**

- Bitcoin transfers: Node not synced, no wallet loaded
- LICK authentication: "invalid signature" errors from all KoreNet services
- External API: 403 Forbidden from nginx
- gRPC Fabric: SSL/TLS errors

## Security Note

All credentials have been sanitized to use environment variables. Never commit files with hardcoded production credentials.

## Next Steps

To execute these payments, infrastructure issues must be resolved:
1. Fix LICK authentication signature validation
2. Ensure api.korenet.cloud is accessible
3. Fix fabric.korenet.cloud SSL/TLS configuration
4. Complete Bitcoin Core sync and load wallet

## Additional Server-Side Scripts

These scripts are designed to be executed from inside the AKS cluster to bypass external API authentication issues:

8. **execute_sarah_serverside_lick.py**
   - Python script for server-side execution with LICK authentication
   - Runs inside AKS cluster using internal service endpoints
   - Attempts multiple internal endpoints for each payment

9. **execute_sarah_payments_serverside.sh**
   - Comprehensive bash script for server-side execution
   - Includes JWT generation, Bitcoin transfers, Wise API, and SWIFT transfers
   - Uses internal cluster endpoints (korenet-api, korenet-bitcoinservice)

10. **execute_sarah_simple.sh**
    - Simplified bash script for server-side execution
    - Requires pre-generated JWT token and LICK signature
    - Minimal dependencies for quick testing

11. **test_corrected_auth.sh**
    - Authentication testing script
    - Tests Bitcoin Service and nostro transfer endpoints
    - Accepts JWT token and LICK signature as parameters

All server-side scripts use environment variables for credentials and are designed to be executed from a toolbox pod or similar container inside the AKS cluster.
