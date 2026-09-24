# Azure PostgreSQL Migration — Full Execution Kit

This directory contains a complete, production-ready toolkit for migrating PostgreSQL databases to Azure PostgreSQL Flexible Server. The kit supports both maintenance-window migrations (pg_dump/pg_restore) and near-zero downtime migrations (Azure DMS).

## Directory Structure

```
azure-postgresql-migration/
├── 0-readme.md                      # This file
├── terraform/
│   ├── main.tf                      # Azure resource provisioning
│   ├── variables.tf                 # Terraform variables
│   └── outputs.tf                   # Terraform outputs
├── scripts/
│   ├── provision_azure.sh           # Azure CLI provisioning
│   ├── create_dms_task.json         # DMS task template
│   ├── migrate_pg_dump.sh           # pg_dump/pg_restore migration
│   ├── migrate_dms.sh               # DMS-based migration
│   ├── validation_checks.sql        # SQL validation queries
│   ├── cutover.sh                   # Cutover orchestration
│   ├── rollback.sh                  # Rollback orchestration
│   └── rotate_secrets.sh            # Secret rotation
├── runbook/
│   └── checklists.md                # Human checklists & approvals
├── config/                          # Configuration files (create as needed)
│   ├── provision.env                # Provisioning configuration
│   ├── migration.env                # Migration configuration
│   ├── cutover.env                  # Cutover configuration
│   ├── dms.env                      # DMS configuration
│   └── secrets.env                  # Secrets configuration
├── logs/                            # Log files (auto-created)
├── dumps/                           # Dump files (auto-created)
└── backups/                         # Backup files (auto-created)
```

## High-Level Migration Flow

```
┌─────────────────────────────────────────────────────────────────────────────┐
│                        PostgreSQL Migration Flow                             │
├─────────────────────────────────────────────────────────────────────────────┤
│                                                                              │
│  1. PROVISION          2. DISCOVERY         3. MIGRATE                       │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                 │
│  │ Terraform or │     │ Pre-flight   │     │ Option A:    │                 │
│  │ Azure CLI    │────▶│ Checks &     │────▶│ pg_dump/     │                 │
│  │              │     │ Validation   │     │ pg_restore   │                 │
│  └──────────────┘     └──────────────┘     │              │                 │
│                                            │ Option B:    │                 │
│                                            │ Azure DMS    │                 │
│                                            └──────────────┘                 │
│                                                   │                          │
│                                                   ▼                          │
│  4. VALIDATE           5. CUTOVER          6. POST-MIGRATION                │
│  ┌──────────────┐     ┌──────────────┐     ┌──────────────┐                 │
│  │ Run SQL      │     │ Freeze       │     │ Monitor      │                 │
│  │ Validation   │────▶│ Source &     │────▶│ Rotate       │                 │
│  │ Checks       │     │ Switch       │     │ Secrets      │                 │
│  └──────────────┘     └──────────────┘     │ Decommission │                 │
│                              │              └──────────────┘                 │
│                              │                                               │
│                              ▼                                               │
│                       ┌──────────────┐                                       │
│                       │ ROLLBACK     │ (if needed)                          │
│                       │ Revert to    │                                       │
│                       │ Source       │                                       │
│                       └──────────────┘                                       │
│                                                                              │
└─────────────────────────────────────────────────────────────────────────────┘
```

## Quick Start

### Prerequisites

- Azure CLI installed and authenticated (`az login`)
- Terraform >= 1.0.0 (for IaC approach)
- PostgreSQL client tools (`pg_dump`, `pg_restore`, `psql`)
- `jq` for JSON processing
- `openssl` for password generation
- Network access to source and target databases

### Step 1: Provision Azure Infrastructure

**Option A: Using Terraform (Recommended)**

```bash
cd terraform

# Initialize Terraform
terraform init

# Review the plan
terraform plan \
  -var="rg_name=korenet-pg-migration" \
  -var="pg_name=korenet-pg-flex" \
  -var="pg_admin=pgadmin" \
  -var="pg_admin_password=YourSecurePassword123!"

# Apply the configuration
terraform apply \
  -var="rg_name=korenet-pg-migration" \
  -var="pg_name=korenet-pg-flex" \
  -var="pg_admin=pgadmin" \
  -var="pg_admin_password=YourSecurePassword123!"
```

**Option B: Using Azure CLI**

```bash
# Set environment variables
export RG_NAME="korenet-pg-migration"
export PG_NAME="korenet-pg-flex"
export ADMIN_USER="pgadmin"
export ADMIN_PW="YourSecurePassword123!"
export LOCATION="eastus"

# Run provisioning script
./scripts/provision_azure.sh
```

### Step 2: Configure Migration

Create configuration files in the `config/` directory:

```bash
mkdir -p config

# Create migration configuration
cat > config/migration.env << 'EOF'
# Source Database
SRC_HOST="source-db.example.com"
SRC_PORT=5432
SRC_DB="korenet"
SRC_USER="postgres"
SRC_PW="source-password"

# Target Database
TGT_HOST="korenet-pg-flex.postgres.database.azure.com"
TGT_PORT=5432
TGT_DB="korenet"
TGT_USER="pgadmin"
TGT_PW="target-password"

# Options
PARALLEL_JOBS=4
EOF
```

### Step 3: Choose Migration Method

**Option A: pg_dump/pg_restore (Maintenance Window)**

Best for:
- Smaller databases (< 100GB)
- When maintenance window is acceptable
- Simpler setup and execution

```bash
# Run migration
./scripts/migrate_pg_dump.sh --config config/migration.env
```

**Option B: Azure DMS (Near-Zero Downtime)**

Best for:
- Larger databases
- Minimal downtime requirements
- Continuous replication needed

```bash
# Configure DMS
export DMS_RESOURCE_GROUP="korenet-pg-migration"
export DMS_SERVICE="korenet-dms"
export DMS_PROJECT="pg-migration"

# Create and start migration task
./scripts/migrate_dms.sh --action create --config config/dms.env
./scripts/migrate_dms.sh --action start
./scripts/migrate_dms.sh --action monitor
```

### Step 4: Validate Migration

```bash
# Run validation on source
PGPASSWORD=$SRC_PW psql -h $SRC_HOST -U $SRC_USER -d $SRC_DB \
  -f scripts/validation_checks.sql > source_validation.txt

# Run validation on target
PGPASSWORD=$TGT_PW psql -h $TGT_HOST -U $TGT_USER -d $TGT_DB \
  -f scripts/validation_checks.sql > target_validation.txt

# Compare results
diff source_validation.txt target_validation.txt
```

### Step 5: Execute Cutover

```bash
# Review cutover checklist
cat runbook/checklists.md

# Execute cutover
./scripts/cutover.sh --config config/cutover.env
```

### Step 6: Post-Migration Tasks

```bash
# Rotate secrets (recommended)
./scripts/rotate_secrets.sh --config config/secrets.env

# Monitor for 72 hours
# Then decommission source database
```

## Migration Options Comparison

| Feature | pg_dump/pg_restore | Azure DMS |
|---------|-------------------|-----------|
| Downtime | Minutes to hours | Seconds to minutes |
| Complexity | Lower | Higher |
| Database Size | Any (slower for large) | Optimized for large |
| Continuous Sync | No | Yes |
| Rollback Window | Until source modified | Until cutover |
| Cost | Free (compute only) | DMS service cost |
| Prerequisites | pg_dump/pg_restore | DMS service, logical replication |

## Configuration Reference

### Terraform Variables

| Variable | Description | Default |
|----------|-------------|---------|
| `rg_name` | Resource group name | Required |
| `pg_name` | PostgreSQL server name | Required |
| `pg_admin` | Admin username | Required |
| `pg_admin_password` | Admin password | Required |
| `location` | Azure region | `eastus` |
| `pg_version` | PostgreSQL version | `14` |
| `sku_name` | Server SKU | `GP_Standard_D4s_v3` |
| `storage_mb` | Storage in MB | `131072` (128GB) |
| `ha_mode` | High availability | `Disabled` |
| `enable_dms` | Enable DMS resources | `false` |
| `enable_key_vault` | Enable Key Vault | `true` |
| `enable_monitoring` | Enable monitoring | `true` |

### Environment Variables

All scripts support configuration via environment variables or config files:

```bash
# Database connections
SRC_HOST, SRC_PORT, SRC_DB, SRC_USER, SRC_PW
TGT_HOST, TGT_PORT, TGT_DB, TGT_USER, TGT_PW

# Azure configuration
RESOURCE_GROUP, KEY_VAULT_NAME, PG_SERVER_NAME

# DMS configuration
DMS_RESOURCE_GROUP, DMS_SERVICE, DMS_PROJECT, DMS_TASK_NAME

# Notifications
TEAMS_WEBHOOK_URL
```

## Safety Features

All scripts include:

- **Layered Rollback Mechanism**: Operations are tracked and can be rolled back in reverse order
- **Dry-Run Mode**: Preview changes without executing (`--dry-run`)
- **Comprehensive Logging**: All operations logged with timestamps
- **Pre-flight Checks**: Validate prerequisites before execution
- **Confirmation Prompts**: Critical operations require explicit confirmation
- **Error Handling**: Automatic rollback on unexpected errors

## Rollback Procedures

If issues occur after cutover:

```bash
# Execute rollback
./scripts/rollback.sh --config config/cutover.env

# For forced rollback (skip confirmations)
./scripts/rollback.sh --config config/cutover.env --force
```

**Rollback Triggers:**
- Critical application failure > 15 minutes
- Data integrity mismatch > 0.1%
- Performance degradation > 3x baseline for > 30 minutes

## Security Considerations

1. **Credentials**: Never commit credentials to version control
2. **Key Vault**: Store all secrets in Azure Key Vault
3. **Network**: Use private endpoints for production
4. **Encryption**: Enable SSL/TLS for all connections
5. **Rotation**: Rotate credentials after migration
6. **Audit**: Enable logging and monitoring

## Troubleshooting

### Common Issues

1. **Connection Failures**
   - Check firewall rules
   - Verify SSL mode in connection string
   - Test with psql directly

2. **Replication Lag (DMS)**
   - Reduce source load during migration
   - Check network bandwidth
   - Increase DMS SKU

3. **Slow Restore**
   - Increase parallel jobs
   - Temporarily increase maintenance_work_mem
   - Check target server metrics

4. **Extension Compatibility**
   - List available extensions on target
   - Check Azure documentation
   - Plan alternatives for unsupported extensions

See `runbook/checklists.md` for detailed troubleshooting guide.

## Support

For issues with this migration kit:
1. Review logs in the `logs/` directory
2. Check the troubleshooting guide in `runbook/checklists.md`
3. Contact the KoreNet infrastructure team

## Important Notes

1. **Replace Placeholders**: All `<<PLACEHOLDER>>` values must be replaced before execution
2. **Test First**: Always test in a non-production environment first
3. **Backup**: Ensure source backup exists before any migration
4. **Network**: Verify network connectivity before starting
5. **Extensions**: Check extension compatibility before migration
6. **Monitoring**: Monitor CPU/IO/storage during migration

## Version History

| Version | Date | Changes |
|---------|------|---------|
| 1.0.0 | 2025-11-29 | Initial release |

---

*This migration kit is part of the KoreNet infrastructure automation suite.*
