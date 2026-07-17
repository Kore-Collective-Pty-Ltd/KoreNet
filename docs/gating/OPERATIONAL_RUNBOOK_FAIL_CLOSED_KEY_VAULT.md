# Operational Runbook: Fail-Closed Key Vault

This runbook describes how to handle Key Vault failures in the KoreNet Genesis gating system.

## Overview

The Genesis gating system implements fail-closed security for Key Vault LICK key retrieval. When Key Vault is unavailable or key retrieval fails, all execution actions are blocked to prevent unauthorized operations.

## Fail-Closed Behavior

When `FAIL_CLOSED_ON_KEYVAULT_ERROR=true` (default):

1. Key Vault retrieval is attempted on startup
2. If retrieval fails, `EXECUTION_DISABLED` is set to `true`
3. All execution actions are blocked, even if gate returns `ALLOW`
4. Only validation-only operations are permitted
5. LICK mode is forced to `VALIDATION_ONLY`

## Symptoms of Key Vault Failure

### Log Messages

```
CRITICAL: FAIL-CLOSED: Key Vault retrieval failed for execution mode. Execution is BLOCKED.
ERROR: Key Vault retrieval failed: <error message>
WARNING: EXECUTION_DISABLED is true, blocking action <action_type>
```

### API Responses

```json
{
  "success": false,
  "error": "Execution disabled due to Key Vault failure (fail-closed)"
}
```

### Status Endpoint

```json
{
  "execution_enabled": false,
  "keyvault_available": false,
  "lick_mode": "VALIDATION_ONLY"
}
```

## Diagnosis

### Step 1: Check Key Vault Connectivity

```bash
# Test Key Vault DNS resolution
nslookup koreconfigsa.vault.azure.net

# Test Key Vault connectivity
curl -I https://koreconfigsa.vault.azure.net
```

### Step 2: Check Azure Credentials

```bash
# Verify service principal credentials
echo $AZURE_CLIENT_ID
echo $AZURE_TENANT_ID

# Test authentication
az login --service-principal \
  -u $AZURE_CLIENT_ID \
  -p $AZURE_CLIENT_SECRET \
  --tenant $AZURE_TENANT_ID

# Test Key Vault access
az keyvault secret show \
  --vault-name koreconfigsa \
  --name KORE-LICK-HMAC-KEY
```

### Step 3: Check Network Configuration

```bash
# Check VNet DNS settings
az network vnet show --name <vnet-name> --resource-group <rg>

# Check Private DNS Zone
az network private-dns zone list --resource-group <rg>

# Check Private Endpoint
az network private-endpoint show --name <endpoint-name> --resource-group <rg>
```

### Step 4: Check Service Logs

```bash
# Python orchestrator logs
kubectl logs -l app=genesis-orchestrator -n korenet

# .NET reconcile service logs
kubectl logs -l app=genesis-reconcile -n korenet

# Sentinel logs
kubectl logs -l app=sentinel -n korenet
```

## Recovery Procedures

### Procedure 1: Key Vault Connectivity Issue

If Key Vault is unreachable due to network issues:

1. Verify VNet has correct DNS settings for Private DNS Zone
2. Create VNet link for Private DNS Zone if missing:
   ```bash
   az network private-dns link vnet create \
     --resource-group <rg> \
     --zone-name privatelink.vaultcore.azure.net \
     --name <link-name> \
     --virtual-network <vnet-id> \
     --registration-enabled false
   ```
3. Verify firewall rules allow Key Vault traffic
4. Restart affected services

### Procedure 2: Authentication Issue

If authentication to Key Vault fails:

1. Verify service principal credentials are correct
2. Check service principal has `Key Vault Secrets User` role:
   ```bash
   az role assignment create \
     --role "Key Vault Secrets User" \
     --assignee $AZURE_CLIENT_ID \
     --scope /subscriptions/<sub>/resourceGroups/<rg>/providers/Microsoft.KeyVault/vaults/koreconfigsa
   ```
3. Regenerate service principal secret if expired
4. Update environment variables with new credentials
5. Restart affected services

### Procedure 3: Secret Not Found

If the LICK key secret does not exist:

1. Verify secret name matches `LICK_SECRET_NAME` environment variable
2. Create secret if missing:
   ```bash
   az keyvault secret set \
     --vault-name koreconfigsa \
     --name KORE-LICK-HMAC-KEY \
     --value "<base64-encoded-key>"
   ```
3. Restart affected services

### Procedure 4: Emergency Bypass (NOT RECOMMENDED)

In extreme emergencies only, with explicit approval:

1. Set `FAIL_CLOSED_ON_KEYVAULT_ERROR=false`
2. Set `DEV_ALLOW_LOCAL_KEYS=true`
3. Set `KORE_LICK_HMAC_KEY=<local-key>`
4. **WARNING**: This bypasses security controls
5. **WARNING**: Never use in production with `GENESIS_MODE=EXECUTE_WITH_HUMAN_GATE`
6. Restore proper configuration as soon as possible

## Prevention

### Monitoring

Set up alerts for:

1. Key Vault availability
2. Secret expiry
3. Service principal credential expiry
4. Network connectivity to Key Vault

### Redundancy

1. Use Azure Key Vault with geo-redundancy
2. Configure backup Key Vault in secondary region
3. Implement automatic failover

### Testing

1. Regularly test Key Vault connectivity
2. Test fail-closed behavior in staging
3. Practice recovery procedures

## Environment Variables

| Variable | Default | Description |
|----------|---------|-------------|
| `AZURE_KEYVAULT_URL` | `https://koreconfigsa.vault.azure.net/` | Key Vault URL |
| `LICK_SECRET_NAME` | `KORE-LICK-HMAC-KEY` | Secret name for LICK key |
| `AZURE_CLIENT_ID` | - | Service principal client ID |
| `AZURE_CLIENT_SECRET` | - | Service principal secret |
| `AZURE_TENANT_ID` | - | Azure tenant ID |
| `FAIL_CLOSED_ON_KEYVAULT_ERROR` | `true` | Enable fail-closed behavior |
| `DEV_ALLOW_LOCAL_KEYS` | `false` | Allow local keys (dev only) |

## Escalation

If unable to resolve Key Vault issues:

1. Contact Azure Support for Key Vault issues
2. Contact KoreNet Operations for credential issues
3. Contact Security Team for emergency bypass approval

## Audit Requirements

All Key Vault failures and recovery actions must be logged:

1. Timestamp of failure
2. Error message
3. Recovery action taken
4. Approver for any bypass
5. Time to recovery
