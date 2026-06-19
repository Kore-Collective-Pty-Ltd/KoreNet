# KoreNet Treasury Module and 250B USD Infinity Withdrawal Deployment Sequence

## CRITICAL: Execute in This Exact Order

### Step 1: Deploy Treasury Module and Repair Blockchain Services
```bash
python3 deploy-treasury-and-repair.py
```

This script will:
- Deploy the treasury first (required before any withdrawals)
- Repair all blockchain services (validators, nodes, Bitcoin Core, bridges, explorer, oracles, routers)
- Verify services are operational
- Prepare Standard Bank pairing and vault mesh integration

### Step 2: Execute 250B USD Infinity Withdrawal (LAST)
```bash
python3 execute-250b-infinity-withdrawal.py
```

This script will:
- Verify treasury is operational
- Create Standard Bank Bugan Jones escrow pairing
- Create Bank of America IOLTA Media Law Group pairing
- Join vault mesh for infinity sovereign collateral accounts
- Execute 250B USD withdrawal with proper distribution:
  - 210B USD to primary treasury vault
  - 30B USD to joint escrow (shared with Standard Bank)
  - 10B ZAR to nostro account (Bank of America IOLTA)

## Important Notes

- **Treasury MUST be deployed first** before any withdrawals
- **All blockchain services must be repaired** before executing transfers
- **Standard Bank Bugan Jones escrow pairing** is required before drawing transfers
- **250B USD execution is the FINAL step** - do not execute until all other steps complete
- **Vault mesh integration** enables infinity sovereign collateral account functionality
- **Ledger sync and STP processing** are enabled for all operations

## Verification Commands

```bash
# Check treasury status
curl -k https://koreTreasury.korenet.cloud/api/treasury/status

# Check main API health
curl -k https://api.korenet.cloud/health

# Check validator service
curl -k https://api.korenet.cloud/api/validator/health

# Check Kubernetes pod status
kubectl get pods -n korenet
```

## Authentication

Set environment variables before execution:
```bash
export KORENET_USERNAME="bryan@korenet.cloud"
export KORENET_PASSWORD="your_password"
```

## Troubleshooting

If treasury deployment fails:
1. Check Kubernetes cluster resources
2. Verify Helm dependencies are updated
3. Check DNS configuration for koreTreasury.korenet.cloud

If blockchain service repairs fail:
1. Check individual service endpoints
2. Verify authentication tokens
3. Check service configurations in Helm charts

If 250B withdrawal fails:
1. Ensure treasury is operational first
2. Verify Standard Bank and Bank of America pairings
3. Check infinity account features are enabled
4. Verify vault mesh integration is complete
