# KoreOps Vault Import & Sync Guide

## Overview

The KoreOps Vault Import system provides enterprise-grade capabilities for importing existing vaults from multiple sources and synchronizing them across all KoreNet systems.

## Features

### Import Sources
- **PayLockX**: Import institutional vaults from PayLockX engine
- **KoreVault**: Import vaults from KoreVault API
- **ControlCenter**: Import vaults from ControlCenter backend
- **JSON Files**: Import from structured JSON files
- **CSV Files**: Import from CSV exports (planned)
- **Database**: Direct database import (planned)
- **API Endpoints**: Custom API integrations

### Synchronization
- **Bidirectional Sync**: Two-way synchronization across all systems
- **Conflict Detection**: Automatic detection of data conflicts
- **Conflict Resolution**: Multiple strategies (latest_wins, local_wins, remote_wins)
- **Real-time Updates**: Continuous synchronization support

## Quick Start

### 1. Import from All Sources

```bash
# Import vaults from all available sources
./koreops-vault-import import-all

# Save results to file
./koreops-vault-import import-all --output vault_report.json
```

### 2. Import from Specific Source

```bash
# Import from PayLockX only
./koreops-vault-import import-paylockx

# Import from KoreVault
./koreops-vault-import import-korevault

# Import from ControlCenter
./koreops-vault-import import-controlcenter
```

### 3. Import from JSON File

```bash
# Import vaults from JSON file
./koreops-vault-import import-json --file /path/to/vaults.json
```

### 4. Bidirectional Sync

```bash
# Sync all vaults across systems
./koreops-vault-import sync --output sync_report.json
```

## JSON File Format

### Example Vault Structure

```json
{
  "vaults": [
    {
      "vault_id": "vault_sasfin_reserve_001",
      "kore_id": "14072501/PRKN-0975-SA1-ZA2-010001",
      "vault_type": "reserve_institutional",
      "bank": "Sasfin Bank",
      "currency": "ZAR",
      "balance": 26000000000.00,
      "compliance_status": "SARB_COMPLIANT",
      "multi_sig": "4-of-7",
      "status": "active",
      "metadata": {
        "created_date": "2024-07-14",
        "region": "ZA",
        "tier": "enterprise"
      }
    }
  ]
}
```

## Programmatic Usage

### Python Import Example

```python
import asyncio
from core.vault_import_service import VaultImportService

async def import_vaults():
    service = VaultImportService()
    
    # Import from all sources
    result = await service.import_all_sources()
    
    print(f"Imported {result['total_vaults_imported']} vaults")
    
    # Get statistics
    stats = service.get_import_statistics()
    print(f"Success rate: {stats['success_rate']}%")
    
    return result

# Run import
result = asyncio.run(import_vaults())
```

### Python Sync Example

```python
import asyncio
from core.vault_sync_service import VaultSyncService

async def sync_vaults(vaults):
    service = VaultSyncService()
    
    # Bidirectional sync
    result = await service.bidirectional_sync(vaults)
    
    print(f"Synced {result['successful_syncs']} vaults")
    print(f"Conflicts: {result['conflicts_detected']}")
    
    return result

# Run sync
result = asyncio.run(sync_vaults(my_vaults))
```

## Kubernetes Deployment

### Run as CronJob

The vault import can be scheduled as a Kubernetes CronJob:

```yaml
apiVersion: batch/v1
kind: CronJob
metadata:
  name: koreops-vault-import
  namespace: koreops
spec:
  schedule: "0 */6 * * *"  # Every 6 hours
  jobTemplate:
    spec:
      template:
        spec:
          containers:
          - name: vault-import
            image: korenetsacr.azurecr.io/koreops:2.4.0
            command: ["/app/koreops-vault-import", "import-all"]
          restartPolicy: OnFailure
```

### Run as Pod

```bash
# Execute vault import in running pod
kubectl exec -n koreops deployment/koreops -- /app/koreops-vault-import import-all

# With output file
kubectl exec -n koreops deployment/koreops -- /app/koreops-vault-import import-all --output /app/logs/vault_import.json
```

## Import Statistics

The import service tracks comprehensive statistics:

- **Total Attempted**: Number of vault imports attempted
- **Successful**: Successfully imported vaults
- **Failed**: Failed import attempts
- **Duplicates**: Duplicate vaults skipped
- **Validated**: Vaults passing validation
- **Success Rate**: Overall success percentage

### View Statistics

```bash
./koreops-vault-import stats
```

## Conflict Resolution Strategies

### 1. Latest Wins (Default)
```python
result = await service.resolve_conflicts(conflicts, strategy="latest_wins")
```
Uses the most recent data based on timestamps.

### 2. Local Wins
```python
result = await service.resolve_conflicts(conflicts, strategy="local_wins")
```
Prioritizes local data over remote.

### 3. Remote Wins
```python
result = await service.resolve_conflicts(conflicts, strategy="remote_wins")
```
Prioritizes remote data over local.

## Validation Rules

Imported vaults must meet these requirements:

- **Required Fields**: `vault_id`
- **Valid Status**: active, suspended, closed
- **Positive Balance**: Balance must be >= 0
- **Valid Currency**: Standard currency codes (USD, EUR, ZAR, etc.)
- **Compliance Status**: Must have compliance status for institutional vaults

## Error Handling

### Common Errors

**Connection Timeout**
```
❌ PayLockX import failed: Connection timeout
```
Solution: Check network connectivity and API availability

**Invalid JSON**
```
❌ JSON file import failed: Invalid JSON format
```
Solution: Validate JSON structure using a JSON validator

**Duplicate Vault**
```
🔄 Duplicate vault detected: vault_id_001
```
Info: Vault already imported, skipping

### Logging

All import operations are logged to:
- Console: Real-time progress
- File: `/app/logs/vault_import_YYYYMMDD_HHMMSS.json`

## Advanced Features

### Custom Import Filters

Filter vaults during import:

```python
async def import_with_filter(min_balance=1000000):
    service = VaultImportService()
    result = await service.import_all_sources()
    
    # Filter by balance
    filtered = [
        v for v in result['imported_vaults']
        if v.get('balance', 0) >= min_balance
    ]
    
    return filtered
```

### Enrichment Pipeline

Add custom data enrichment:

```python
async def enrich_vault_data(vault):
    # Add custom metadata
    vault['enriched_at'] = datetime.utcnow().isoformat()
    vault['risk_score'] = calculate_risk_score(vault)
    vault['compliance_check'] = await check_compliance(vault)
    return vault
```

## API Endpoints (Future)

When KoreOps API is running, vault import can be triggered via REST:

```bash
# Import from all sources
curl -X POST https://koreops.korenet.cloud/api/v1/vaults/import/all

# Import from specific source
curl -X POST https://koreops.korenet.cloud/api/v1/vaults/import/paylockx

# Check import status
curl https://koreops.korenet.cloud/api/v1/vaults/import/status
```

## Monitoring

### Prometheus Metrics (Planned)

- `koreops_vault_imports_total`: Total vault imports
- `koreops_vault_imports_successful`: Successful imports
- `koreops_vault_imports_failed`: Failed imports
- `koreops_vault_sync_duration_seconds`: Sync operation duration

### Grafana Dashboard (Planned)

Monitor vault imports with:
- Import rate over time
- Success/failure ratio
- Source distribution
- Conflict resolution metrics

## Troubleshooting

### Import Failures

1. **Check API Connectivity**
   ```bash
   curl https://paylockx.korenet.cloud/health
   ```

2. **Verify Authentication**
   Ensure proper authentication tokens are configured

3. **Review Logs**
   ```bash
   kubectl logs -n koreops deployment/koreops | grep "vault_import"
   ```

### Sync Issues

1. **Check Network Latency**
   High latency can cause sync timeouts

2. **Review Conflict Logs**
   Check `/app/logs/` for conflict details

3. **Verify Data Integrity**
   Ensure source data is valid before sync

## Best Practices

1. **Schedule Regular Imports**: Run imports every 6-12 hours
2. **Monitor Success Rates**: Alert on < 95% success rate
3. **Review Conflicts**: Manually review and resolve critical conflicts
4. **Backup Before Sync**: Create backups before major sync operations
5. **Test with Small Batches**: Test import/sync with small datasets first
6. **Use Output Files**: Always save results for audit trails
7. **Validate Data**: Validate imported data before production use

## Support

For issues or questions:
- Check logs in `/app/logs/`
- Review import statistics
- Contact KoreOps support team

## Version History

- **v2.4.0**: Initial vault import and sync implementation
- **v2.5.0** (Planned): API endpoints, Prometheus metrics
- **v3.0.0** (Planned): AI-powered conflict resolution, predictive analytics
