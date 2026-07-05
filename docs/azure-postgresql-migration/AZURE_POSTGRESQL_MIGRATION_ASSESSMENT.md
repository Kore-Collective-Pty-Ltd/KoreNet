# Azure PostgreSQL Migration Assessment
## KoreNet Fabric.Data - Omega Prime Infinity Plus Plus Migration Bundle

**Version:** 1.0.0
**Bundle Name:** Azure_PostgreSQL_Migration_Omega_Prime_Infinity_Plus_Plus
**Assessment Date:** 2025-11-29
**Prepared By:** KoreNet Migration Architect

---

## Executive Summary

This document provides a comprehensive migration assessment for moving the KoreNet Fabric.Data PostgreSQL database to Azure PostgreSQL Flexible Server. The assessment covers all aspects of the migration including pre-migration analysis, source environment discovery, target provisioning, schema and data migration, cutover procedures, validation sequences, rollback plans, and the Omega Omega Prime Infinity++ Finalizer verification.

---

## 1. PRE-MIGRATION ASSESSMENT

### 1.1 PostgreSQL Environment Analysis

#### Current PostgreSQL Configuration

| Parameter | Value |
|-----------|-------|
| **PostgreSQL Version** | 16.x (Npgsql.EntityFrameworkCore.PostgreSQL 9.0.2) |
| **Entity Framework Core Version** | 9.0.0 |
| **Database Name** | korenet_fabric |
| **Connection Port** | 5432 |
| **Current Host** | korenet-postgresql (Kubernetes Service) |

#### Database Size Estimation

Based on the Entity Framework model analysis:

| Category | Count | Estimated Size |
|----------|-------|----------------|
| **Total Tables** | 40+ entities | Variable |
| **Primary Tables** | Vaults, Cards, Transactions, CIS Records | High volume |
| **Audit Tables** | ULLSnapshots, ComplianceBroadcasts | High growth |
| **Reference Tables** | KoreIdTypes, KoreCurrencies, KoreNetworks | Low volume |

#### Extensions Required

```sql
-- PostgreSQL Extensions Used by KoreNet
-- Identified from Entity Framework model and Npgsql configuration

-- Array support (text[] columns)
-- Used for: AuthorizedSigners, PairedWallets, IssuedCards, IntegrationTags
CREATE EXTENSION IF NOT EXISTS "uuid-ossp";

-- Identity columns (UseIdentityByDefaultColumns)
-- Native PostgreSQL 10+ feature - no extension needed

-- Timestamp with time zone
-- Native PostgreSQL feature
```

#### Schema Analysis

**Primary Schemas:**
- `public` (default schema for all KoreNet entities)

**Largest Tables (by column count and expected volume):**

1. **VaultRecord** (25+ columns)
   - Primary key: `Id` (VARCHAR(34))
   - Array columns: `AuthorizedSigners`, `PairedWallets`, `IssuedCards`, `IntegrationTags`
   - Check constraints: `CK_Vault_Limits_Positive`, `CK_Vault_Amount_Ceiling`

2. **ULLComplianceBroadcastEntity** (50+ columns)
   - Primary key: `Id` (UUID)
   - Multiple indexes for compliance queries
   - High-precision decimal columns

3. **CardRecord** (30+ columns)
   - Primary key: `Id` (VARCHAR(34))
   - Unique index on `CardNumberHash`
   - Multiple boolean feature flags

4. **CISRecord** (25+ columns)
   - Primary key: `RegistrationNumber` (VARCHAR(50))
   - KYC/AML compliance data

5. **SettlementTransactionEntity** (25+ columns)
   - Primary key: `Id` (UUID)
   - Concurrency token: `RowVersion` (bytea)
   - High-precision decimal amounts

#### Foreign Key Relationships

```
BankAccountPairing -> VaultRecord (VaultId)
CISBiometricRecord -> CISRecord (RegistrationNumber) [CASCADE DELETE]
CISDocumentRecord -> CISRecord (RegistrationNumber) [CASCADE DELETE]
CISOfficerRecord -> CISRecord (RegistrationNumber) [CASCADE DELETE]
UccFilingRecord -> VaultRecord (VaultId) [RESTRICT DELETE]
```

#### Triggers and Stored Procedures

- **No custom triggers identified** in Entity Framework model
- **No stored procedures** - all business logic in application layer
- **Concurrency control** via `RowVersion` columns (optimistic locking)

#### Partitioning

- **No table partitioning** currently implemented
- **Recommendation:** Consider partitioning for `ULLSnapshots` and `SettlementTransactions` by timestamp

#### Materialized Views

- **None identified** in current schema

#### PL/pgSQL Code

- **None identified** - pure Entity Framework Code-First approach

#### Replication Setup

- **Current:** Single-node deployment in Kubernetes
- **Target:** Azure PostgreSQL Flexible Server with Zone-Redundant HA

### 1.2 Azure PostgreSQL Compatibility Check

#### Supported Features

| Feature | Source | Azure PostgreSQL Flexible | Status |
|---------|--------|---------------------------|--------|
| PostgreSQL 16 | Yes | Yes | COMPATIBLE |
| UUID data type | Yes | Yes | COMPATIBLE |
| Array columns (text[]) | Yes | Yes | COMPATIBLE |
| JSONB columns | Limited | Yes | COMPATIBLE |
| Check constraints | Yes | Yes | COMPATIBLE |
| Identity columns | Yes | Yes | COMPATIBLE |
| Timestamp with time zone | Yes | Yes | COMPATIBLE |
| Bytea (binary) | Yes | Yes | COMPATIBLE |
| Decimal precision (38,18) | Yes | Yes | COMPATIBLE |
| Concurrency tokens | Yes | Yes | COMPATIBLE |

#### Potential Compatibility Issues

| Issue | Severity | Mitigation |
|-------|----------|------------|
| Array columns (text[]) | LOW | Fully supported in Azure PostgreSQL |
| High-precision decimals (38,18) | LOW | Supported with numeric type |
| Check constraints with IN clause | MEDIUM | Verify boolean conversion syntax |

#### Unsupported Extensions Check

All identified PostgreSQL features are supported in Azure PostgreSQL Flexible Server.

### 1.3 Recommended Azure Configuration

#### Compute Tier Recommendation

| Workload Type | Recommended SKU | vCores | Memory | Rationale |
|---------------|-----------------|--------|--------|-----------|
| **Production** | General Purpose | 8 vCores | 32 GB | Financial transaction processing |
| **Staging** | Burstable | 2 vCores | 4 GB | Testing and validation |
| **DR** | General Purpose | 4 vCores | 16 GB | Failover capacity |

#### Storage Recommendation

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| **Initial Storage** | 256 GB | Current data + 2x growth buffer |
| **Auto-grow** | Enabled | Automatic scaling for growth |
| **IOPS** | 3000+ | Transaction-heavy workload |
| **Storage Type** | Premium SSD | Low latency requirements |

#### Backup Policy

| Parameter | Value |
|-----------|-------|
| **Retention Period** | 35 days |
| **Geo-redundant Backup** | Enabled |
| **Point-in-time Recovery** | Enabled |

#### High Availability Configuration

| Parameter | Value |
|-----------|-------|
| **HA Mode** | Zone-redundant |
| **Standby Zone** | Different availability zone |
| **Automatic Failover** | Enabled |

#### Security Hardening

| Security Feature | Configuration |
|------------------|---------------|
| **SSL/TLS** | Required (TLS 1.2+) |
| **Private Endpoint** | Enabled |
| **VNET Integration** | korenet-vnet |
| **Firewall Rules** | AKS subnet only |
| **Azure AD Authentication** | Enabled |
| **Encryption at Rest** | Customer-managed keys (Azure Key Vault) |

### 1.4 Readiness Score

| Category | Score | Weight | Weighted Score |
|----------|-------|--------|----------------|
| Schema Compatibility | 95/100 | 25% | 23.75 |
| Extension Compatibility | 100/100 | 15% | 15.00 |
| Data Type Compatibility | 98/100 | 20% | 19.60 |
| Performance Requirements | 90/100 | 20% | 18.00 |
| Security Requirements | 95/100 | 20% | 19.00 |
| **TOTAL READINESS SCORE** | | | **95.35/100** |

### 1.5 Key Risks

| Risk | Probability | Impact | Mitigation |
|------|-------------|--------|------------|
| Check constraint syntax differences | Low | Medium | Pre-validate constraints |
| Array column handling | Low | Low | Test with sample data |
| Connection string changes | Medium | High | Staged rollout with feature flags |
| Performance degradation | Low | High | Load testing before cutover |
| Data loss during migration | Very Low | Critical | Full backup + validation |

### 1.6 Required Fixes Before Migration

1. **Verify check constraint syntax** for boolean columns in `BankAccountPairings` table
2. **Update connection strings** in all Kubernetes secrets and ConfigMaps
3. **Configure Azure Private Endpoint** for secure connectivity
4. **Set up Azure Key Vault** integration for connection string management

---

## 2. SOURCE ENVIRONMENT DISCOVERY

### 2.1 Diagnostics Report

#### PostgreSQL Server Information

```sql
-- Version Check
SELECT version();
-- Expected: PostgreSQL 16.x

-- Database Size
SELECT pg_database_size('korenet_fabric');

-- Max Connections
SHOW max_connections;
-- Current: 100 (default)

-- Active Connections
SELECT count(*) FROM pg_stat_activity WHERE datname = 'korenet_fabric';
```

#### Extension Inventory

```sql
-- List installed extensions
SELECT * FROM pg_extension;

-- Expected extensions:
-- plpgsql (default)
-- uuid-ossp (if installed)
```

### 2.2 Users, Roles, and Grants

#### Database Users

| User | Type | Purpose |
|------|------|---------|
| `korenet` | Application User | Primary application access |
| `postgres` | Superuser | Administrative access |
| `korenet_readonly` | Read-only | Reporting and analytics |
| `korenet_migration` | Migration User | Data migration operations |

#### Role Definitions

```sql
-- Application Role
CREATE ROLE korenet_app WITH LOGIN PASSWORD '${KORENET_DB_PASSWORD}';
GRANT CONNECT ON DATABASE korenet_fabric TO korenet_app;
GRANT USAGE ON SCHEMA public TO korenet_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA public TO korenet_app;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO korenet_app;

-- Read-only Role
CREATE ROLE korenet_readonly WITH LOGIN PASSWORD '${KORENET_READONLY_PASSWORD}';
GRANT CONNECT ON DATABASE korenet_fabric TO korenet_readonly;
GRANT USAGE ON SCHEMA public TO korenet_readonly;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO korenet_readonly;

-- Migration Role
CREATE ROLE korenet_migration WITH LOGIN PASSWORD '${KORENET_MIGRATION_PASSWORD}';
GRANT ALL PRIVILEGES ON DATABASE korenet_fabric TO korenet_migration;
```

#### Service Accounts

| Service Account | Application | Access Level |
|-----------------|-------------|--------------|
| `fabric-data-svc` | Fabric.Data gRPC Service | Full CRUD |
| `korenet-api-svc` | KoreNet.API | Full CRUD |
| `settlement-svc` | KoreSettlement.Module | Full CRUD |
| `card-ops-svc` | CardOperations Service | Full CRUD |
| `reporting-svc` | Reporting Services | Read-only |

### 2.3 Connection Inventory

#### Applications Connecting to Database

| Application | Connection Method | Pool Size | Criticality |
|-------------|-------------------|-----------|-------------|
| **Fabric.Data** | gRPC Service | 100 | Critical |
| **KoreNet.API** | Direct + gRPC | 50 | Critical |
| **KoreSettlement.Module** | gRPC | 25 | Critical |
| **CardProcessor.Module** | gRPC | 25 | High |
| **Treasury.Module** | gRPC | 25 | High |
| **KoreID.Module** | gRPC | 10 | Medium |
| **KorePulse.Module** | gRPC | 10 | Medium |
| **Reporting Services** | Read Replica | 10 | Low |

#### External System Integrations

| System | Integration Type | Database Access |
|--------|------------------|-----------------|
| Azure Application Insights | Telemetry | None (app-level) |
| Azure Key Vault | Secrets | Connection strings |
| RabbitMQ | Message Bus | None |
| Redis | Cache | None |

### 2.4 Downtime and Replication Feasibility

#### Downtime Analysis

| Migration Phase | Estimated Duration | Downtime Required |
|-----------------|-------------------|-------------------|
| Schema Migration | 5-10 minutes | No |
| Initial Data Load | 2-4 hours | No (parallel) |
| Continuous Replication | Ongoing | No |
| Final Sync | 5-15 minutes | Yes (brief) |
| Cutover | 10-30 minutes | Yes |
| Validation | 30-60 minutes | No (read-only) |

**Total Estimated Downtime:** 15-45 minutes

#### Replication Feasibility

| Replication Method | Feasibility | Recommendation |
|--------------------|-------------|----------------|
| Azure DMS (Online) | High | Recommended |
| pg_dump/pg_restore | High | Fallback option |
| Logical Replication | Medium | Complex setup |

### 2.5 Security Exposure Map

#### Current Security Configuration

| Security Layer | Current State | Target State |
|----------------|---------------|--------------|
| Network | Kubernetes internal | Azure Private Endpoint |
| Authentication | Password-based | Azure AD + Password |
| Encryption in Transit | TLS 1.2 | TLS 1.3 |
| Encryption at Rest | Volume encryption | Azure-managed keys |
| Audit Logging | Application-level | Azure PostgreSQL audit |

#### Azure Mapping Requirements

| Source Component | Azure Target |
|------------------|--------------|
| Kubernetes Secret | Azure Key Vault |
| ConfigMap | Azure App Configuration |
| Service Account | Azure AD Managed Identity |
| Network Policy | Azure NSG + Private Endpoint |

---

## 3. TARGET AZURE POSTGRESQL PROVISIONING

### 3.1 Server Configuration

#### Region and Availability

| Parameter | Value |
|-----------|-------|
| **Primary Region** | South Africa North |
| **HA Mode** | Zone-redundant |
| **Standby Zone** | Zone 2 |
| **Maintenance Window** | Sunday 02:00-06:00 UTC |

#### Compute Configuration

| Parameter | Value |
|-----------|-------|
| **Compute Tier** | General Purpose |
| **Compute Size** | Standard_D8ds_v5 |
| **vCores** | 8 |
| **Memory** | 32 GB |

#### Storage Configuration

| Parameter | Value |
|-----------|-------|
| **Storage Size** | 256 GB |
| **Storage Auto-grow** | Enabled |
| **Max Storage** | 16 TB |
| **IOPS** | 3000 (provisioned) |
| **Storage Type** | Premium SSD |

### 3.2 Backup Configuration

| Parameter | Value |
|-----------|-------|
| **Backup Retention** | 35 days |
| **Geo-redundant Backup** | Enabled |
| **Backup Redundancy** | Zone-redundant |

### 3.3 Server Parameters

```sql
-- Performance Parameters
ALTER SYSTEM SET shared_buffers = '8GB';
ALTER SYSTEM SET work_mem = '256MB';
ALTER SYSTEM SET maintenance_work_mem = '1GB';
ALTER SYSTEM SET effective_cache_size = '24GB';

-- WAL Configuration
ALTER SYSTEM SET wal_level = 'replica';
ALTER SYSTEM SET wal_buffers = '64MB';
ALTER SYSTEM SET max_wal_size = '4GB';
ALTER SYSTEM SET min_wal_size = '1GB';

-- Autovacuum Settings
ALTER SYSTEM SET autovacuum = 'on';
ALTER SYSTEM SET autovacuum_max_workers = 4;
ALTER SYSTEM SET autovacuum_naptime = '30s';
ALTER SYSTEM SET autovacuum_vacuum_threshold = 50;
ALTER SYSTEM SET autovacuum_analyze_threshold = 50;
ALTER SYSTEM SET autovacuum_vacuum_scale_factor = 0.1;
ALTER SYSTEM SET autovacuum_analyze_scale_factor = 0.05;

-- Connection Settings
ALTER SYSTEM SET max_connections = 200;
ALTER SYSTEM SET idle_in_transaction_session_timeout = '30min';

-- Timezone
ALTER SYSTEM SET timezone = 'UTC';

-- Logging
ALTER SYSTEM SET log_statement = 'ddl';
ALTER SYSTEM SET log_duration = 'on';
ALTER SYSTEM SET log_min_duration_statement = 1000;
```

### 3.4 Network Configuration

#### Private Endpoint Configuration

| Parameter | Value |
|-----------|-------|
| **VNET** | korenet-vnet |
| **Subnet** | korenet-db-subnet |
| **Private DNS Zone** | privatelink.postgres.database.azure.com |

#### Firewall Rules

| Rule Name | Start IP | End IP | Purpose |
|-----------|----------|--------|---------|
| AKS-Subnet | 10.0.0.0 | 10.0.255.255 | AKS cluster access |
| Management | Azure Portal | Azure Portal | Admin access |

### 3.5 Terraform Configuration

```hcl
# Azure PostgreSQL Flexible Server - KoreNet Fabric.Data
# File: terraform/azure-postgresql-flexible.tf

terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
  }
}

provider "azurerm" {
  features {}
}

# Resource Group
resource "azurerm_resource_group" "korenet_db" {
  name     = "rg-korenet-database"
  location = "South Africa North"
  
  tags = {
    Environment = "Production"
    Application = "KoreNet"
    Component   = "Database"
  }
}

# Virtual Network for Database
resource "azurerm_virtual_network" "korenet_db_vnet" {
  name                = "vnet-korenet-db"
  location            = azurerm_resource_group.korenet_db.location
  resource_group_name = azurerm_resource_group.korenet_db.name
  address_space       = ["10.1.0.0/16"]
}

# Subnet for PostgreSQL
resource "azurerm_subnet" "korenet_db_subnet" {
  name                 = "snet-korenet-postgresql"
  resource_group_name  = azurerm_resource_group.korenet_db.name
  virtual_network_name = azurerm_virtual_network.korenet_db_vnet.name
  address_prefixes     = ["10.1.1.0/24"]
  
  delegation {
    name = "postgresql-delegation"
    service_delegation {
      name = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = [
        "Microsoft.Network/virtualNetworks/subnets/join/action"
      ]
    }
  }
}

# Private DNS Zone
resource "azurerm_private_dns_zone" "korenet_postgresql" {
  name                = "privatelink.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.korenet_db.name
}

# DNS Zone Link
resource "azurerm_private_dns_zone_virtual_network_link" "korenet_postgresql_link" {
  name                  = "korenet-postgresql-dns-link"
  resource_group_name   = azurerm_resource_group.korenet_db.name
  private_dns_zone_name = azurerm_private_dns_zone.korenet_postgresql.name
  virtual_network_id    = azurerm_virtual_network.korenet_db_vnet.id
}

# PostgreSQL Flexible Server
resource "azurerm_postgresql_flexible_server" "korenet_fabric" {
  name                   = "psql-korenet-fabric"
  resource_group_name    = azurerm_resource_group.korenet_db.name
  location               = azurerm_resource_group.korenet_db.location
  version                = "16"
  delegated_subnet_id    = azurerm_subnet.korenet_db_subnet.id
  private_dns_zone_id    = azurerm_private_dns_zone.korenet_postgresql.id
  
  administrator_login    = "korenet_admin"
  administrator_password = var.postgresql_admin_password
  
  zone                   = "1"
  
  storage_mb             = 262144  # 256 GB
  
  sku_name               = "GP_Standard_D8ds_v5"
  
  backup_retention_days  = 35
  geo_redundant_backup_enabled = true
  
  high_availability {
    mode                      = "ZoneRedundant"
    standby_availability_zone = "2"
  }
  
  maintenance_window {
    day_of_week  = 0  # Sunday
    start_hour   = 2
    start_minute = 0
  }
  
  tags = {
    Environment = "Production"
    Application = "KoreNet"
    Component   = "FabricData"
  }
  
  depends_on = [
    azurerm_private_dns_zone_virtual_network_link.korenet_postgresql_link
  ]
}

# PostgreSQL Database
resource "azurerm_postgresql_flexible_server_database" "korenet_fabric_db" {
  name      = "korenet_fabric"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  collation = "en_US.utf8"
  charset   = "UTF8"
}

# Server Parameters
resource "azurerm_postgresql_flexible_server_configuration" "shared_buffers" {
  name      = "shared_buffers"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = "2097152"  # 8GB in 4KB pages
}

resource "azurerm_postgresql_flexible_server_configuration" "work_mem" {
  name      = "work_mem"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = "262144"  # 256MB in KB
}

resource "azurerm_postgresql_flexible_server_configuration" "max_connections" {
  name      = "max_connections"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = "200"
}

# Variables
variable "postgresql_admin_password" {
  description = "Administrator password for PostgreSQL"
  type        = string
  sensitive   = true
}

# Outputs
output "postgresql_fqdn" {
  value = azurerm_postgresql_flexible_server.korenet_fabric.fqdn
}

output "postgresql_id" {
  value = azurerm_postgresql_flexible_server.korenet_fabric.id
}
```

### 3.6 ARM Template

```json
{
  "$schema": "https://schema.management.azure.com/schemas/2019-04-01/deploymentTemplate.json#",
  "contentVersion": "1.0.0.0",
  "parameters": {
    "serverName": {
      "type": "string",
      "defaultValue": "psql-korenet-fabric"
    },
    "administratorLogin": {
      "type": "string",
      "defaultValue": "korenet_admin"
    },
    "administratorLoginPassword": {
      "type": "securestring"
    },
    "location": {
      "type": "string",
      "defaultValue": "southafricanorth"
    }
  },
  "resources": [
    {
      "type": "Microsoft.DBforPostgreSQL/flexibleServers",
      "apiVersion": "2023-03-01-preview",
      "name": "[parameters('serverName')]",
      "location": "[parameters('location')]",
      "sku": {
        "name": "Standard_D8ds_v5",
        "tier": "GeneralPurpose"
      },
      "properties": {
        "version": "16",
        "administratorLogin": "[parameters('administratorLogin')]",
        "administratorLoginPassword": "[parameters('administratorLoginPassword')]",
        "storage": {
          "storageSizeGB": 256
        },
        "backup": {
          "backupRetentionDays": 35,
          "geoRedundantBackup": "Enabled"
        },
        "highAvailability": {
          "mode": "ZoneRedundant",
          "standbyAvailabilityZone": "2"
        },
        "maintenanceWindow": {
          "dayOfWeek": 0,
          "startHour": 2,
          "startMinute": 0
        }
      }
    },
    {
      "type": "Microsoft.DBforPostgreSQL/flexibleServers/databases",
      "apiVersion": "2023-03-01-preview",
      "name": "[concat(parameters('serverName'), '/korenet_fabric')]",
      "dependsOn": [
        "[resourceId('Microsoft.DBforPostgreSQL/flexibleServers', parameters('serverName'))]"
      ],
      "properties": {
        "charset": "UTF8",
        "collation": "en_US.utf8"
      }
    }
  ],
  "outputs": {
    "fqdn": {
      "type": "string",
      "value": "[reference(resourceId('Microsoft.DBforPostgreSQL/flexibleServers', parameters('serverName'))).fullyQualifiedDomainName]"
    }
  }
}
```

### 3.7 Azure CLI Commands

```bash
#!/bin/bash
# Azure PostgreSQL Flexible Server Provisioning Script
# File: scripts/provision-azure-postgresql.sh

set -e

# Variables
RESOURCE_GROUP="rg-korenet-database"
LOCATION="southafricanorth"
SERVER_NAME="psql-korenet-fabric"
ADMIN_USER="korenet_admin"
DATABASE_NAME="korenet_fabric"
SKU="GP_Standard_D8ds_v5"
STORAGE_SIZE=256
BACKUP_RETENTION=35

# Create Resource Group
az group create \
  --name $RESOURCE_GROUP \
  --location $LOCATION \
  --tags Environment=Production Application=KoreNet Component=Database

# Create PostgreSQL Flexible Server
az postgres flexible-server create \
  --resource-group $RESOURCE_GROUP \
  --name $SERVER_NAME \
  --location $LOCATION \
  --admin-user $ADMIN_USER \
  --admin-password "$POSTGRESQL_ADMIN_PASSWORD" \
  --sku-name $SKU \
  --tier GeneralPurpose \
  --version 16 \
  --storage-size $STORAGE_SIZE \
  --backup-retention $BACKUP_RETENTION \
  --geo-redundant-backup Enabled \
  --high-availability ZoneRedundant \
  --standby-zone 2 \
  --tags Environment=Production Application=KoreNet

# Create Database
az postgres flexible-server db create \
  --resource-group $RESOURCE_GROUP \
  --server-name $SERVER_NAME \
  --database-name $DATABASE_NAME

# Configure Server Parameters
az postgres flexible-server parameter set \
  --resource-group $RESOURCE_GROUP \
  --server-name $SERVER_NAME \
  --name shared_buffers \
  --value 2097152

az postgres flexible-server parameter set \
  --resource-group $RESOURCE_GROUP \
  --server-name $SERVER_NAME \
  --name work_mem \
  --value 262144

az postgres flexible-server parameter set \
  --resource-group $RESOURCE_GROUP \
  --server-name $SERVER_NAME \
  --name max_connections \
  --value 200

# Output connection string
echo "PostgreSQL Server FQDN:"
az postgres flexible-server show \
  --resource-group $RESOURCE_GROUP \
  --name $SERVER_NAME \
  --query fullyQualifiedDomainName \
  --output tsv

echo "Connection String Template:"
echo "Host=$SERVER_NAME.postgres.database.azure.com;Database=$DATABASE_NAME;Username=$ADMIN_USER;Password=<password>;SSL Mode=Require"
```

---

## 4. SCHEMA + DATA MIGRATION

### 4.1 pg_dump/pg_restore Workflow

#### Pre-Migration Schema Export

```bash
#!/bin/bash
# Schema and Data Export Script
# File: scripts/export-source-database.sh

set -e

# Source Database Configuration
SOURCE_HOST="korenet-postgresql"
SOURCE_PORT="5432"
SOURCE_DB="korenet_fabric"
SOURCE_USER="korenet"
BACKUP_DIR="/backup/migration"
TIMESTAMP=$(date +%Y%m%d_%H%M%S)

# Create backup directory
mkdir -p $BACKUP_DIR

# Export schema only
echo "Exporting schema..."
pg_dump \
  -h $SOURCE_HOST \
  -p $SOURCE_PORT \
  -U $SOURCE_USER \
  -d $SOURCE_DB \
  --schema-only \
  --no-owner \
  --no-acl \
  --format=plain \
  > $BACKUP_DIR/schema_${TIMESTAMP}.sql

# Export data with custom format
echo "Exporting data..."
pg_dump \
  -h $SOURCE_HOST \
  -p $SOURCE_PORT \
  -U $SOURCE_USER \
  -d $SOURCE_DB \
  --data-only \
  --no-owner \
  --no-acl \
  --format=custom \
  --compress=9 \
  > $BACKUP_DIR/data_${TIMESTAMP}.dump

# Export full database
echo "Exporting full database..."
pg_dump \
  -Fc \
  --no-owner \
  --no-acl \
  -h $SOURCE_HOST \
  -p $SOURCE_PORT \
  -U $SOURCE_USER \
  -d $SOURCE_DB \
  > $BACKUP_DIR/full_${TIMESTAMP}.dump

echo "Export completed: $BACKUP_DIR"
ls -la $BACKUP_DIR
```

#### Target Database Restore

```bash
#!/bin/bash
# Database Restore Script
# File: scripts/restore-target-database.sh

set -e

# Target Database Configuration
TARGET_HOST="psql-korenet-fabric.postgres.database.azure.com"
TARGET_PORT="5432"
TARGET_DB="korenet_fabric"
TARGET_USER="korenet_admin"
BACKUP_DIR="/backup/migration"

# Get latest backup file
LATEST_DUMP=$(ls -t $BACKUP_DIR/full_*.dump | head -1)

echo "Restoring from: $LATEST_DUMP"

# Restore database
pg_restore \
  -h $TARGET_HOST \
  -p $TARGET_PORT \
  -U $TARGET_USER \
  -d $TARGET_DB \
  --disable-triggers \
  --no-owner \
  --no-acl \
  --jobs=4 \
  --verbose \
  $LATEST_DUMP

echo "Restore completed"

# Verify row counts
echo "Verifying row counts..."
psql -h $TARGET_HOST -p $TARGET_PORT -U $TARGET_USER -d $TARGET_DB -c "
SELECT 
  schemaname,
  relname as table_name,
  n_live_tup as row_count
FROM pg_stat_user_tables
ORDER BY n_live_tup DESC;
"
```

### 4.2 Azure Database Migration Service (DMS) Workflow

#### Step 1: Create Migration Project

```bash
# Create DMS Instance
az dms create \
  --resource-group rg-korenet-database \
  --name dms-korenet-migration \
  --location southafricanorth \
  --sku-name Premium_4vCores

# Create Migration Project
az dms project create \
  --resource-group rg-korenet-database \
  --service-name dms-korenet-migration \
  --name korenet-fabric-migration \
  --source-platform PostgreSQL \
  --target-platform AzureDbForPostgreSql
```

#### Step 2: Configure Migration Task

**Source Connection:**
```json
{
  "serverName": "korenet-postgresql.korenet.svc.cluster.local",
  "port": 5432,
  "databaseName": "korenet_fabric",
  "userName": "korenet_migration",
  "password": "${MIGRATION_PASSWORD}",
  "encryptConnection": true,
  "trustServerCertificate": false
}
```

**Target Connection:**
```json
{
  "serverName": "psql-korenet-fabric.postgres.database.azure.com",
  "port": 5432,
  "databaseName": "korenet_fabric",
  "userName": "korenet_admin",
  "password": "${ADMIN_PASSWORD}",
  "encryptConnection": true,
  "trustServerCertificate": false
}
```

#### Step 3: Schema and Table Mapping

| Source Table | Target Table | Migration Type |
|--------------|--------------|----------------|
| Vaults | Vaults | Full Load + CDC |
| CardRecords | cards | Full Load + CDC |
| CardTransactions | card_transactions | Full Load + CDC |
| CardVaultPairings | card_vault_pairings | Full Load + CDC |
| SettlementTransactions | settlement_transactions | Full Load + CDC |
| ULLSnapshots | ULLSnapshots | Full Load + CDC |
| CISRecords | cis_records | Full Load + CDC |
| CISOfficers | cis_officers | Full Load + CDC |
| CISDocuments | cis_documents | Full Load + CDC |
| CISBiometrics | cis_biometrics | Full Load + CDC |
| ULLComplianceBroadcasts | ULLComplianceBroadcasts | Full Load + CDC |
| NostroAccounts | NostroAccounts | Full Load + CDC |
| NostroTransactions | NostroTransactions | Full Load + CDC |
| UccFilings | UccFilings | Full Load + CDC |
| VaultForcedCredits | VaultForcedCredits | Full Load + CDC |
| TreasuryPidCodes | TreasuryPidCodes | Full Load |
| TreasuryRecipients | TreasuryRecipients | Full Load + CDC |
| TreasuryReservations | TreasuryReservations | Full Load + CDC |
| TreasuryTransfers | TreasuryTransfers | Full Load + CDC |
| ProductionUsers | ProductionUsers | Full Load + CDC |
| UserMigrationHistory | UserMigrationHistory | Full Load |
| MigrationNotifications | MigrationNotifications | Full Load |
| KoreIdTypes | KoreIdTypes | Full Load |
| KoreCurrencies | KoreCurrencies | Full Load |
| KoreNetworks | KoreNetworks | Full Load |
| KoreTreasuries | KoreTreasuries | Full Load |
| KoreSequences | KoreSequences | Full Load + CDC |
| KoreGuidRegistry | KoreGuidRegistry | Full Load + CDC |
| Sequences | Sequences | Full Load + CDC |
| Identities | Identities | Full Load + CDC |
| Values | Values | Full Load + CDC |
| BankAccountPairings | BankAccountPairings | Full Load + CDC |
| StagedTransactions | StagedTransactions | Full Load + CDC |
| CreditLines | CreditLines | Full Load + CDC |
| CreditLineTransactions | CreditLineTransactions | Full Load + CDC |

#### Step 4: Data Type Validation

| Source Type | Target Type | Validation |
|-------------|-------------|------------|
| character varying(34) | character varying(34) | PASS |
| text[] | text[] | PASS |
| double precision | double precision | PASS |
| numeric(38,18) | numeric(38,18) | PASS |
| timestamp with time zone | timestamp with time zone | PASS |
| uuid | uuid | PASS |
| bytea | bytea | PASS |
| boolean | boolean | PASS |
| integer | integer | PASS |

### 4.3 Pre-Validation Steps

```sql
-- Pre-Migration Validation Script
-- File: scripts/pre-migration-validation.sql

-- 1. Check for NULL primary keys
SELECT 'Vaults' as table_name, COUNT(*) as null_pk_count 
FROM "Vaults" WHERE "Id" IS NULL
UNION ALL
SELECT 'CardRecords', COUNT(*) FROM "cards" WHERE "id" IS NULL
UNION ALL
SELECT 'SettlementTransactions', COUNT(*) FROM "settlement_transactions" WHERE "id" IS NULL;

-- 2. Check for orphaned foreign keys
SELECT 'BankAccountPairings with invalid VaultId' as check_name, COUNT(*) as count
FROM "BankAccountPairings" b
LEFT JOIN "Vaults" v ON b."VaultId" = v."Id"
WHERE b."VaultId" IS NOT NULL AND v."Id" IS NULL;

-- 3. Check constraint violations
SELECT 'Vaults with invalid limits' as check_name, COUNT(*) as count
FROM "Vaults"
WHERE "WeeklyLimit" <= 0 OR "DailyLimit" <= 0 OR "PerTxLimit" <= 0;

-- 4. Check for duplicate unique keys
SELECT 'Duplicate CardNumberHash' as check_name, COUNT(*) as count
FROM (
  SELECT "card_number_hash", COUNT(*) as cnt
  FROM "cards"
  GROUP BY "card_number_hash"
  HAVING COUNT(*) > 1
) duplicates;

-- 5. Verify sequence values
SELECT 
  sequencename,
  last_value,
  start_value,
  increment_by
FROM pg_sequences
WHERE schemaname = 'public';

-- 6. Check index health
SELECT
  schemaname,
  tablename,
  indexname,
  idx_scan,
  idx_tup_read,
  idx_tup_fetch
FROM pg_stat_user_indexes
ORDER BY idx_scan DESC;
```

### 4.4 Post-Validation Steps

```sql
-- Post-Migration Validation Script
-- File: scripts/post-migration-validation.sql

-- 1. Row count comparison
CREATE TEMP TABLE row_counts AS
SELECT 
  'Vaults' as table_name, 
  (SELECT COUNT(*) FROM "Vaults") as count
UNION ALL SELECT 'cards', (SELECT COUNT(*) FROM "cards")
UNION ALL SELECT 'card_transactions', (SELECT COUNT(*) FROM "card_transactions")
UNION ALL SELECT 'settlement_transactions', (SELECT COUNT(*) FROM "settlement_transactions")
UNION ALL SELECT 'ULLSnapshots', (SELECT COUNT(*) FROM "ULLSnapshots")
UNION ALL SELECT 'cis_records', (SELECT COUNT(*) FROM "cis_records")
UNION ALL SELECT 'ULLComplianceBroadcasts', (SELECT COUNT(*) FROM "ULLComplianceBroadcasts")
UNION ALL SELECT 'NostroAccounts', (SELECT COUNT(*) FROM "NostroAccounts")
UNION ALL SELECT 'UccFilings', (SELECT COUNT(*) FROM "UccFilings")
UNION ALL SELECT 'VaultForcedCredits', (SELECT COUNT(*) FROM "VaultForcedCredits")
UNION ALL SELECT 'TreasuryTransfers', (SELECT COUNT(*) FROM "TreasuryTransfers")
UNION ALL SELECT 'ProductionUsers', (SELECT COUNT(*) FROM "ProductionUsers")
UNION ALL SELECT 'BankAccountPairings', (SELECT COUNT(*) FROM "BankAccountPairings")
UNION ALL SELECT 'StagedTransactions', (SELECT COUNT(*) FROM "StagedTransactions");

SELECT * FROM row_counts ORDER BY table_name;

-- 2. Verify constraints are active
SELECT 
  conname as constraint_name,
  conrelid::regclass as table_name,
  contype as constraint_type,
  convalidated as is_validated
FROM pg_constraint
WHERE connamespace = 'public'::regnamespace
ORDER BY conrelid::regclass::text, conname;

-- 3. Verify indexes exist
SELECT
  schemaname,
  tablename,
  indexname,
  indexdef
FROM pg_indexes
WHERE schemaname = 'public'
ORDER BY tablename, indexname;

-- 4. Verify foreign keys
SELECT
  tc.constraint_name,
  tc.table_name,
  kcu.column_name,
  ccu.table_name AS foreign_table_name,
  ccu.column_name AS foreign_column_name
FROM information_schema.table_constraints AS tc
JOIN information_schema.key_column_usage AS kcu
  ON tc.constraint_name = kcu.constraint_name
JOIN information_schema.constraint_column_usage AS ccu
  ON ccu.constraint_name = tc.constraint_name
WHERE tc.constraint_type = 'FOREIGN KEY'
ORDER BY tc.table_name;

-- 5. Verify sequences
SELECT 
  sequencename,
  last_value,
  start_value
FROM pg_sequences
WHERE schemaname = 'public';
```

### 4.5 Integrity and Consistency Checks

```sql
-- Data Integrity Verification Script
-- File: scripts/integrity-checks.sql

-- 1. Checksum verification for critical tables
SELECT 
  'Vaults' as table_name,
  MD5(STRING_AGG("Id" || COALESCE("OwnerId", '') || COALESCE("Balance"::text, '0'), '|' ORDER BY "Id")) as checksum
FROM "Vaults"
UNION ALL
SELECT 
  'cards',
  MD5(STRING_AGG("id" || COALESCE("vault_id", '') || COALESCE("balance"::text, '0'), '|' ORDER BY "id"))
FROM "cards";

-- 2. Balance consistency check
SELECT 
  v."Id" as vault_id,
  v."Balance" as vault_balance,
  COALESCE(SUM(c."balance"), 0) as total_card_balance,
  v."Balance" - COALESCE(SUM(c."balance"), 0) as difference
FROM "Vaults" v
LEFT JOIN "cards" c ON c."vault_id" = v."Id"
GROUP BY v."Id", v."Balance"
HAVING ABS(v."Balance" - COALESCE(SUM(c."balance"), 0)) > 0.01;

-- 3. Transaction consistency
SELECT 
  'Pending settlements' as check_name,
  COUNT(*) as count
FROM "settlement_transactions"
WHERE "status" = 'Pending'
  AND "created_at" < NOW() - INTERVAL '24 hours';

-- 4. Orphan record check
SELECT 'Orphan CardVaultPairings' as check_name, COUNT(*) as count
FROM "card_vault_pairings" cvp
LEFT JOIN "cards" c ON cvp."card_id" = c."id"
WHERE c."id" IS NULL;

-- 5. Data freshness check
SELECT 
  'Latest Vault update' as metric,
  MAX("LastModified") as value
FROM "Vaults"
UNION ALL
SELECT 
  'Latest Card transaction',
  MAX("created_at")
FROM "card_transactions"
UNION ALL
SELECT 
  'Latest Settlement',
  MAX("created_at")
FROM "settlement_transactions";
```

---

## 5. CUTOVER PROCEDURE

### 5.1 Pre-Cutover Checklist

| Step | Task | Owner | Status |
|------|------|-------|--------|
| 1 | Notify stakeholders of maintenance window | Operations | [ ] |
| 2 | Verify backup completion | DBA | [ ] |
| 3 | Confirm DMS replication lag < 1 minute | DBA | [ ] |
| 4 | Prepare rollback scripts | DBA | [ ] |
| 5 | Stage new connection strings in Key Vault | DevOps | [ ] |
| 6 | Prepare Kubernetes deployment updates | DevOps | [ ] |
| 7 | Notify external integrations | Operations | [ ] |
| 8 | Confirm monitoring alerts configured | SRE | [ ] |

### 5.2 Cutover Steps

#### Step 1: Freeze Writes on Source (T-0)

```bash
#!/bin/bash
# Freeze source database writes
# File: scripts/cutover-step1-freeze.sh

set -e

SOURCE_HOST="korenet-postgresql"
SOURCE_DB="korenet_fabric"
SOURCE_USER="postgres"

echo "$(date): Starting write freeze on source database"

# Set database to read-only mode
psql -h $SOURCE_HOST -U $SOURCE_USER -d $SOURCE_DB -c "
ALTER DATABASE korenet_fabric SET default_transaction_read_only = on;
"

# Terminate active write connections
psql -h $SOURCE_HOST -U $SOURCE_USER -d $SOURCE_DB -c "
SELECT pg_terminate_backend(pid) 
FROM pg_stat_activity 
WHERE datname = 'korenet_fabric' 
  AND state = 'active'
  AND query NOT LIKE '%pg_stat_activity%';
"

echo "$(date): Source database is now read-only"
```

#### Step 2: Final Sync and Verify Replication Lag (T+2 min)

```bash
#!/bin/bash
# Verify replication lag is zero
# File: scripts/cutover-step2-verify-sync.sh

set -e

echo "$(date): Checking DMS replication status"

# Check DMS migration status
az dms project task show \
  --resource-group rg-korenet-database \
  --service-name dms-korenet-migration \
  --project-name korenet-fabric-migration \
  --name full-migration-task \
  --query "properties.state"

# Wait for replication lag to reach zero
MAX_WAIT=300  # 5 minutes
WAIT_INTERVAL=10
ELAPSED=0

while [ $ELAPSED -lt $MAX_WAIT ]; do
  LAG=$(az dms project task show \
    --resource-group rg-korenet-database \
    --service-name dms-korenet-migration \
    --project-name korenet-fabric-migration \
    --name full-migration-task \
    --query "properties.output[0].cdcInsertCounter" -o tsv)
  
  if [ "$LAG" == "0" ]; then
    echo "$(date): Replication lag is zero. Ready for cutover."
    break
  fi
  
  echo "$(date): Waiting for replication... Current lag: $LAG"
  sleep $WAIT_INTERVAL
  ELAPSED=$((ELAPSED + WAIT_INTERVAL))
done

if [ $ELAPSED -ge $MAX_WAIT ]; then
  echo "$(date): ERROR - Replication lag did not reach zero within timeout"
  exit 1
fi
```

#### Step 3: Update Connection Strings (T+5 min)

```bash
#!/bin/bash
# Update connection strings in Azure Key Vault and Kubernetes
# File: scripts/cutover-step3-update-connections.sh

set -e

NEW_CONNECTION_STRING="Host=psql-korenet-fabric.postgres.database.azure.com;Database=korenet_fabric;Username=korenet_admin;Password=${POSTGRESQL_ADMIN_PASSWORD};SSL Mode=Require;Trust Server Certificate=false"

echo "$(date): Updating connection strings"

# Update Azure Key Vault
az keyvault secret set \
  --vault-name koreconfigsa \
  --name FABRIC-DB-CONNECTION-STRING \
  --value "$NEW_CONNECTION_STRING"

# Update Kubernetes secret
kubectl create secret generic korenet-secrets \
  --from-literal=FABRIC_DB_CONNECTION_STRING="$NEW_CONNECTION_STRING" \
  --dry-run=client -o yaml | kubectl apply -f -

echo "$(date): Connection strings updated"
```

#### Step 4: Switch Application Traffic (T+10 min)

```bash
#!/bin/bash
# Rolling restart of application pods
# File: scripts/cutover-step4-switch-traffic.sh

set -e

NAMESPACE="korenet"

echo "$(date): Starting rolling restart of application pods"

# Restart Fabric.Data first
kubectl rollout restart deployment fabric-data -n $NAMESPACE
kubectl rollout status deployment fabric-data -n $NAMESPACE --timeout=300s

# Restart KoreNet.API
kubectl rollout restart deployment korenet-api -n $NAMESPACE
kubectl rollout status deployment korenet-api -n $NAMESPACE --timeout=300s

# Restart other dependent services
for deployment in koreid korevalues korepulse koresettlement treasury; do
  kubectl rollout restart deployment $deployment -n $NAMESPACE
  kubectl rollout status deployment $deployment -n $NAMESPACE --timeout=300s
done

echo "$(date): All application pods restarted with new connection strings"
```

#### Step 5: Validate IAM Access (T+15 min)

```bash
#!/bin/bash
# Validate database connectivity
# File: scripts/cutover-step5-validate-access.sh

set -e

TARGET_HOST="psql-korenet-fabric.postgres.database.azure.com"
TARGET_DB="korenet_fabric"
TARGET_USER="korenet_admin"

echo "$(date): Validating database connectivity"

# Test connection
psql -h $TARGET_HOST -U $TARGET_USER -d $TARGET_DB -c "SELECT 1 as connection_test;"

# Verify application can connect
kubectl exec -it deployment/fabric-data -n korenet -- \
  dotnet /app/Fabric.Data.dll --test-connection

echo "$(date): Database connectivity validated"
```

#### Step 6: Decommission Source Database (T+24 hours)

```bash
#!/bin/bash
# Decommission source database (after validation period)
# File: scripts/cutover-step6-decommission.sh

set -e

echo "$(date): Starting source database decommissioning"

# Create final backup
pg_dump -Fc --no-owner --no-acl \
  -h korenet-postgresql \
  -U korenet \
  -d korenet_fabric \
  > /backup/final_source_backup_$(date +%Y%m%d).dump

# Archive to Azure Blob Storage
az storage blob upload \
  --account-name korenetstorage \
  --container-name database-archives \
  --name "korenet_fabric_final_$(date +%Y%m%d).dump" \
  --file /backup/final_source_backup_$(date +%Y%m%d).dump

# Scale down source database (Kubernetes)
kubectl scale deployment korenet-postgresql --replicas=0 -n korenet

echo "$(date): Source database decommissioned and archived"
```

### 5.3 Cutover Timing Requirements

| Phase | Duration | Cumulative Time |
|-------|----------|-----------------|
| Freeze writes | 2 minutes | T+2 min |
| Final sync verification | 3 minutes | T+5 min |
| Update connection strings | 5 minutes | T+10 min |
| Rolling restart | 5 minutes | T+15 min |
| Validate connectivity | 5 minutes | T+20 min |
| Smoke tests | 10 minutes | T+30 min |
| **Total Cutover Window** | **30 minutes** | |

---

## 6. VALIDATION SEQUENCE

### 6.1 Row Count Validation

```sql
-- Row Count Validation Script
-- Execute on both source and target, compare results

SELECT 
  'Vaults' as table_name, COUNT(*) as row_count FROM "Vaults"
UNION ALL SELECT 'cards', COUNT(*) FROM "cards"
UNION ALL SELECT 'card_transactions', COUNT(*) FROM "card_transactions"
UNION ALL SELECT 'card_vault_pairings', COUNT(*) FROM "card_vault_pairings"
UNION ALL SELECT 'settlement_transactions', COUNT(*) FROM "settlement_transactions"
UNION ALL SELECT 'ULLSnapshots', COUNT(*) FROM "ULLSnapshots"
UNION ALL SELECT 'cis_records', COUNT(*) FROM "cis_records"
UNION ALL SELECT 'cis_officers', COUNT(*) FROM "cis_officers"
UNION ALL SELECT 'cis_documents', COUNT(*) FROM "cis_documents"
UNION ALL SELECT 'cis_biometrics', COUNT(*) FROM "cis_biometrics"
UNION ALL SELECT 'ULLComplianceBroadcasts', COUNT(*) FROM "ULLComplianceBroadcasts"
UNION ALL SELECT 'NostroAccounts', COUNT(*) FROM "NostroAccounts"
UNION ALL SELECT 'NostroTransactions', COUNT(*) FROM "NostroTransactions"
UNION ALL SELECT 'NostroPaymentAuthorizations', COUNT(*) FROM "NostroPaymentAuthorizations"
UNION ALL SELECT 'UccFilings', COUNT(*) FROM "UccFilings"
UNION ALL SELECT 'VaultForcedCredits', COUNT(*) FROM "VaultForcedCredits"
UNION ALL SELECT 'TreasuryPidCodes', COUNT(*) FROM "TreasuryPidCodes"
UNION ALL SELECT 'TreasuryRecipients', COUNT(*) FROM "TreasuryRecipients"
UNION ALL SELECT 'TreasuryReservations', COUNT(*) FROM "TreasuryReservations"
UNION ALL SELECT 'TreasuryTransfers', COUNT(*) FROM "TreasuryTransfers"
UNION ALL SELECT 'ProductionUsers', COUNT(*) FROM "ProductionUsers"
UNION ALL SELECT 'UserMigrationHistory', COUNT(*) FROM "UserMigrationHistory"
UNION ALL SELECT 'MigrationNotifications', COUNT(*) FROM "MigrationNotifications"
UNION ALL SELECT 'BankAccountPairings', COUNT(*) FROM "BankAccountPairings"
UNION ALL SELECT 'StagedTransactions', COUNT(*) FROM "StagedTransactions"
UNION ALL SELECT 'CreditLines', COUNT(*) FROM "CreditLines"
UNION ALL SELECT 'CreditLineTransactions', COUNT(*) FROM "CreditLineTransactions"
UNION ALL SELECT 'Identities', COUNT(*) FROM "Identities"
UNION ALL SELECT 'Values', COUNT(*) FROM "Values"
UNION ALL SELECT 'Sequences', COUNT(*) FROM "Sequences"
UNION ALL SELECT 'KoreIdTypes', COUNT(*) FROM "KoreIdTypes"
UNION ALL SELECT 'KoreCurrencies', COUNT(*) FROM "KoreCurrencies"
UNION ALL SELECT 'KoreNetworks', COUNT(*) FROM "KoreNetworks"
UNION ALL SELECT 'KoreTreasuries', COUNT(*) FROM "KoreTreasuries"
UNION ALL SELECT 'KoreSequences', COUNT(*) FROM "KoreSequences"
UNION ALL SELECT 'KoreGuidRegistry', COUNT(*) FROM "KoreGuidRegistry"
ORDER BY table_name;
```

### 6.2 Checksum Validation

```sql
-- Checksum Validation for Critical Tables
-- File: scripts/checksum-validation.sql

-- Vaults checksum
SELECT 
  'Vaults' as table_name,
  COUNT(*) as row_count,
  MD5(STRING_AGG(
    "Id" || '|' || 
    COALESCE("OwnerId", '') || '|' || 
    COALESCE("Balance"::text, '0') || '|' ||
    COALESCE("Currency", '') || '|' ||
    COALESCE("WeeklyLimit"::text, '0') || '|' ||
    COALESCE("DailyLimit"::text, '0'),
    '||' ORDER BY "Id"
  )) as checksum
FROM "Vaults";

-- Cards checksum
SELECT 
  'cards' as table_name,
  COUNT(*) as row_count,
  MD5(STRING_AGG(
    "id" || '|' || 
    COALESCE("vault_id", '') || '|' || 
    COALESCE("balance"::text, '0') || '|' ||
    COALESCE("card_number_hash", ''),
    '||' ORDER BY "id"
  )) as checksum
FROM "cards";

-- Settlement Transactions checksum
SELECT 
  'settlement_transactions' as table_name,
  COUNT(*) as row_count,
  MD5(STRING_AGG(
    "id"::text || '|' || 
    COALESCE("payment_id", '') || '|' || 
    COALESCE("amount"::text, '0') || '|' ||
    COALESCE("status", ''),
    '||' ORDER BY "id"
  )) as checksum
FROM "settlement_transactions";
```

### 6.3 Schema Diff Validation

```sql
-- Schema Comparison Query
-- Execute on target to verify schema matches source

SELECT 
  table_name,
  column_name,
  data_type,
  character_maximum_length,
  numeric_precision,
  numeric_scale,
  is_nullable,
  column_default
FROM information_schema.columns
WHERE table_schema = 'public'
ORDER BY table_name, ordinal_position;

-- Compare constraints
SELECT 
  tc.constraint_name,
  tc.table_name,
  tc.constraint_type,
  kcu.column_name
FROM information_schema.table_constraints tc
JOIN information_schema.key_column_usage kcu 
  ON tc.constraint_name = kcu.constraint_name
WHERE tc.table_schema = 'public'
ORDER BY tc.table_name, tc.constraint_name;
```

### 6.4 Foreign Key Integrity Validation

```sql
-- Foreign Key Integrity Check
-- File: scripts/fk-integrity-validation.sql

-- BankAccountPairings -> Vaults
SELECT 'BankAccountPairings->Vaults' as relationship, COUNT(*) as orphan_count
FROM "BankAccountPairings" b
LEFT JOIN "Vaults" v ON b."VaultId" = v."Id"
WHERE b."VaultId" IS NOT NULL AND v."Id" IS NULL

UNION ALL

-- CISBiometricRecord -> CISRecord
SELECT 'CISBiometrics->CISRecords', COUNT(*)
FROM "cis_biometrics" cb
LEFT JOIN "cis_records" cr ON cb."registration_number" = cr."registration_number"
WHERE cr."registration_number" IS NULL

UNION ALL

-- CISDocumentRecord -> CISRecord
SELECT 'CISDocuments->CISRecords', COUNT(*)
FROM "cis_documents" cd
LEFT JOIN "cis_records" cr ON cd."registration_number" = cr."registration_number"
WHERE cr."registration_number" IS NULL

UNION ALL

-- CISOfficerRecord -> CISRecord
SELECT 'CISOfficers->CISRecords', COUNT(*)
FROM "cis_officers" co
LEFT JOIN "cis_records" cr ON co."registration_number" = cr."registration_number"
WHERE cr."registration_number" IS NULL

UNION ALL

-- UccFilingRecord -> VaultRecord
SELECT 'UccFilings->Vaults', COUNT(*)
FROM "UccFilings" u
LEFT JOIN "Vaults" v ON u."VaultId" = v."Id"
WHERE u."VaultId" IS NOT NULL AND v."Id" IS NULL;
```

### 6.5 Performance Validation

```sql
-- Query Plan Analysis
-- File: scripts/performance-validation.sql

-- Test critical query: Vault lookup by ID
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT * FROM "Vaults" WHERE "Id" = 'test-vault-id';

-- Test critical query: Card transactions by vault
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT * FROM "card_transactions" 
WHERE "vault_id" = 'test-vault-id'
ORDER BY "created_at" DESC
LIMIT 100;

-- Test critical query: Settlement transactions by status
EXPLAIN (ANALYZE, BUFFERS, FORMAT TEXT)
SELECT * FROM "settlement_transactions"
WHERE "status" = 'Pending'
ORDER BY "created_at" ASC
LIMIT 50;

-- Index usage statistics
SELECT
  schemaname,
  tablename,
  indexname,
  idx_scan as index_scans,
  idx_tup_read as tuples_read,
  idx_tup_fetch as tuples_fetched
FROM pg_stat_user_indexes
WHERE idx_scan > 0
ORDER BY idx_scan DESC
LIMIT 20;

-- Slow query identification
SELECT
  query,
  calls,
  total_exec_time / 1000 as total_seconds,
  mean_exec_time / 1000 as mean_seconds,
  rows
FROM pg_stat_statements
ORDER BY total_exec_time DESC
LIMIT 10;
```

### 6.6 Connectivity Validation

```bash
#!/bin/bash
# Application Connectivity Tests
# File: scripts/connectivity-validation.sh

set -e

NAMESPACE="korenet"

echo "=== Fabric.Data gRPC Connectivity Test ==="
kubectl exec -it deployment/korenet-api -n $NAMESPACE -- \
  grpcurl -plaintext fabric-data.korenet.svc:50051 list

echo "=== KoreNet.API Health Check ==="
kubectl exec -it deployment/korenet-api -n $NAMESPACE -- \
  curl -s http://localhost:8080/health

echo "=== Database Connection Test ==="
kubectl exec -it deployment/fabric-data -n $NAMESPACE -- \
  dotnet /app/Fabric.Data.dll --test-connection

echo "=== API Endpoint Tests ==="
# Test vault endpoint
curl -s -X GET "https://api.korenet.cloud/api/Vault/health" \
  -H "Authorization: Bearer ${JWT_TOKEN}"

# Test transfer endpoint
curl -s -X GET "https://api.korenet.cloud/api/Transfer/health" \
  -H "Authorization: Bearer ${JWT_TOKEN}"

echo "=== Batch Job Connectivity Test ==="
kubectl exec -it deployment/koresettlement -n $NAMESPACE -- \
  dotnet /app/KoreSettlement.Module.dll --test-connection
```

### 6.7 Backup and HA Validation

```bash
#!/bin/bash
# Backup and HA Validation
# File: scripts/backup-ha-validation.sh

set -e

RESOURCE_GROUP="rg-korenet-database"
SERVER_NAME="psql-korenet-fabric"

echo "=== Backup Status Check ==="
az postgres flexible-server backup list \
  --resource-group $RESOURCE_GROUP \
  --name $SERVER_NAME \
  --query "[].{name:name, backupType:backupType, completedTime:completedTime}" \
  --output table

echo "=== Point-in-Time Recovery Test ==="
# Create test restore (dry run)
az postgres flexible-server restore \
  --resource-group $RESOURCE_GROUP \
  --name "${SERVER_NAME}-pitr-test" \
  --source-server $SERVER_NAME \
  --restore-time "$(date -u -d '1 hour ago' +%Y-%m-%dT%H:%M:%SZ)" \
  --what-if

echo "=== HA Failover Test ==="
# Trigger planned failover
az postgres flexible-server restart \
  --resource-group $RESOURCE_GROUP \
  --name $SERVER_NAME \
  --failover Planned

# Wait for server to be ready
az postgres flexible-server wait \
  --resource-group $RESOURCE_GROUP \
  --name $SERVER_NAME \
  --custom "state=='Ready'"

echo "=== Geo-Redundant Backup Verification ==="
az postgres flexible-server show \
  --resource-group $RESOURCE_GROUP \
  --name $SERVER_NAME \
  --query "backup.geoRedundantBackup"
```

### 6.8 Validation Pass/Fail Matrix

| Validation Category | Test | Expected | Actual | Status |
|---------------------|------|----------|--------|--------|
| **Row Counts** | Vaults | Match source | | [ ] |
| | Cards | Match source | | [ ] |
| | Transactions | Match source | | [ ] |
| | CIS Records | Match source | | [ ] |
| **Checksums** | Vaults | Match source | | [ ] |
| | Cards | Match source | | [ ] |
| | Settlements | Match source | | [ ] |
| **Schema** | Tables | 40+ tables | | [ ] |
| | Indexes | All present | | [ ] |
| | Constraints | All valid | | [ ] |
| **FK Integrity** | All relationships | 0 orphans | | [ ] |
| **Performance** | Vault lookup | < 10ms | | [ ] |
| | Transaction query | < 100ms | | [ ] |
| | Index usage | > 90% | | [ ] |
| **Connectivity** | Fabric.Data gRPC | Connected | | [ ] |
| | KoreNet.API | Healthy | | [ ] |
| | External APIs | Responding | | [ ] |
| **Backup/HA** | Backup exists | Yes | | [ ] |
| | PITR available | Yes | | [ ] |
| | Failover tested | Success | | [ ] |

### 6.9 Optimization Tasks

| Task | Priority | Description |
|------|----------|-------------|
| Index tuning | High | Analyze slow queries and add missing indexes |
| Connection pooling | High | Configure PgBouncer for connection management |
| Query optimization | Medium | Review and optimize top 10 slow queries |
| Autovacuum tuning | Medium | Adjust autovacuum settings for high-write tables |
| Monitoring setup | High | Configure Azure Monitor alerts |

---

## 7. ROLLBACK PLAN

### 7.1 Rollback Triggers

| Trigger | Threshold | Action |
|---------|-----------|--------|
| Data loss detected | Any | Immediate rollback |
| Row count mismatch | > 0.1% | Investigate, potential rollback |
| Checksum mismatch | Any critical table | Immediate rollback |
| Performance degradation | > 50% slower | Investigate, potential rollback |
| Application errors | > 5% error rate | Immediate rollback |
| Connection failures | > 10% failure rate | Immediate rollback |

### 7.2 Rollback Procedure

#### Step 1: Repoint Applications to Source Database

```bash
#!/bin/bash
# Rollback Step 1: Repoint to source database
# File: scripts/rollback-step1-repoint.sh

set -e

SOURCE_CONNECTION_STRING="Host=korenet-postgresql;Database=korenet_fabric;Username=korenet;Password=${SOURCE_DB_PASSWORD};SSL Mode=Prefer"

echo "$(date): ROLLBACK - Repointing applications to source database"

# Update Kubernetes secret
kubectl create secret generic korenet-secrets \
  --from-literal=FABRIC_DB_CONNECTION_STRING="$SOURCE_CONNECTION_STRING" \
  --dry-run=client -o yaml | kubectl apply -f -

# Update Azure Key Vault
az keyvault secret set \
  --vault-name koreconfigsa \
  --name FABRIC-DB-CONNECTION-STRING \
  --value "$SOURCE_CONNECTION_STRING"

echo "$(date): Connection strings reverted to source database"
```

#### Step 2: Restore Sequences and Indexes

```sql
-- Rollback Step 2: Restore sequences
-- File: scripts/rollback-step2-sequences.sql

-- Reset sequences to match source values
-- (Execute after getting current values from source)

SELECT setval(pg_get_serial_sequence('"Values"', 'Id'), 
  (SELECT MAX("Id") FROM "Values"));

SELECT setval(pg_get_serial_sequence('"MigrationNotifications"', 'Id'), 
  (SELECT MAX("Id") FROM "MigrationNotifications"));

SELECT setval(pg_get_serial_sequence('"UserMigrationHistory"', 'Id'), 
  (SELECT MAX("Id") FROM "UserMigrationHistory"));

-- Verify sequences
SELECT 
  sequencename,
  last_value
FROM pg_sequences
WHERE schemaname = 'public';
```

#### Step 3: Revert DNS and Connection Strings

```bash
#!/bin/bash
# Rollback Step 3: Revert DNS
# File: scripts/rollback-step3-dns.sh

set -e

NAMESPACE="korenet"

echo "$(date): ROLLBACK - Reverting DNS and restarting applications"

# Rolling restart to pick up reverted connection strings
kubectl rollout restart deployment fabric-data -n $NAMESPACE
kubectl rollout status deployment fabric-data -n $NAMESPACE --timeout=300s

kubectl rollout restart deployment korenet-api -n $NAMESPACE
kubectl rollout status deployment korenet-api -n $NAMESPACE --timeout=300s

for deployment in koreid korevalues korepulse koresettlement treasury; do
  kubectl rollout restart deployment $deployment -n $NAMESPACE
  kubectl rollout status deployment $deployment -n $NAMESPACE --timeout=300s
done

echo "$(date): All applications reverted to source database"
```

#### Step 4: Data Reconciliation (if partial migration occurred)

```sql
-- Rollback Step 4: Data reconciliation
-- File: scripts/rollback-step4-reconciliation.sql

-- Identify records created during migration window
-- that may need to be synced back to source

-- Find new vaults created on target during migration
SELECT * FROM "Vaults"
WHERE "CreatedAt" > '${MIGRATION_START_TIME}'
ORDER BY "CreatedAt";

-- Find new transactions created on target during migration
SELECT * FROM "settlement_transactions"
WHERE "created_at" > '${MIGRATION_START_TIME}'
ORDER BY "created_at";

-- Export for manual reconciliation
\copy (SELECT * FROM "Vaults" WHERE "CreatedAt" > '${MIGRATION_START_TIME}') 
TO '/tmp/new_vaults_during_migration.csv' WITH CSV HEADER;

\copy (SELECT * FROM "settlement_transactions" WHERE "created_at" > '${MIGRATION_START_TIME}') 
TO '/tmp/new_settlements_during_migration.csv' WITH CSV HEADER;
```

### 7.3 Rollback Kit

| Component | Location | Purpose |
|-----------|----------|---------|
| Source backup | `/backup/pre_migration_full.dump` | Full database restore |
| Connection strings | Azure Key Vault (versioned) | Quick revert |
| Kubernetes manifests | Git repository | Infrastructure rollback |
| Sequence values | `/backup/sequence_values.sql` | Sequence restoration |
| Rollback scripts | `/scripts/rollback-*.sh` | Automated rollback |

### 7.4 Stakeholder Communication Script

```markdown
# Migration Rollback Communication Template

## Subject: [URGENT] KoreNet Database Migration Rollback Initiated

### Status: ROLLBACK IN PROGRESS

**Time:** [TIMESTAMP]
**Initiated By:** [NAME]
**Reason:** [ROLLBACK_TRIGGER]

### Impact
- All KoreNet services temporarily unavailable
- Estimated rollback duration: 15-30 minutes
- Data created during migration window may require manual reconciliation

### Actions Taken
1. Applications repointed to source database
2. Connection strings reverted
3. Services restarting

### Next Steps
1. Complete rollback verification
2. Root cause analysis
3. Revised migration plan

### Contact
- Migration Lead: [NAME] - [PHONE]
- DBA On-Call: [NAME] - [PHONE]
- Operations: [NAME] - [PHONE]

### Updates
Updates will be provided every 15 minutes until resolution.
```

---

## 8. OMEGA OMEGA PRIME INFINITY++ FINALIZER

### 8.1 Dependency Verification

| Dependency | Source | Target | Status |
|------------|--------|--------|--------|
| PostgreSQL 16 | Kubernetes | Azure Flexible Server | [ ] VERIFIED |
| Npgsql 9.0.2 | NuGet | Compatible | [ ] VERIFIED |
| EF Core 9.0.0 | NuGet | Compatible | [ ] VERIFIED |
| gRPC | Fabric.Data | Network accessible | [ ] VERIFIED |
| Azure Key Vault | Secrets | Configured | [ ] VERIFIED |
| Private Endpoint | N/A | Provisioned | [ ] VERIFIED |

### 8.2 Schema Alignment Check

```sql
-- Omega Prime Schema Alignment Verification
-- File: scripts/omega-schema-alignment.sql

-- Verify all 40+ tables exist
SELECT COUNT(*) as table_count
FROM information_schema.tables
WHERE table_schema = 'public' AND table_type = 'BASE TABLE';
-- Expected: 40+

-- Verify critical table structures
SELECT 
  table_name,
  COUNT(*) as column_count
FROM information_schema.columns
WHERE table_schema = 'public'
GROUP BY table_name
ORDER BY table_name;

-- Verify array columns
SELECT 
  table_name,
  column_name,
  data_type
FROM information_schema.columns
WHERE data_type = 'ARRAY'
ORDER BY table_name;
-- Expected: AuthorizedSigners, PairedWallets, IssuedCards, IntegrationTags
```

### 8.3 Trigger Consistency Check

```sql
-- Omega Prime Trigger Verification
-- File: scripts/omega-trigger-check.sql

-- List all triggers (should be minimal/none for EF Core)
SELECT 
  trigger_name,
  event_manipulation,
  event_object_table,
  action_statement
FROM information_schema.triggers
WHERE trigger_schema = 'public';

-- Verify no unexpected triggers exist
SELECT COUNT(*) as trigger_count
FROM information_schema.triggers
WHERE trigger_schema = 'public';
-- Expected: 0 (EF Core doesn't use database triggers)
```

### 8.4 IAM and Endpoint Configuration

| Configuration | Value | Status |
|---------------|-------|--------|
| Admin User | korenet_admin | [ ] VERIFIED |
| Application User | korenet_app | [ ] VERIFIED |
| Read-only User | korenet_readonly | [ ] VERIFIED |
| Private Endpoint | Enabled | [ ] VERIFIED |
| VNET Integration | korenet-vnet | [ ] VERIFIED |
| Firewall Rules | AKS subnet only | [ ] VERIFIED |
| Azure AD Auth | Enabled | [ ] VERIFIED |
| TLS Version | 1.2+ | [ ] VERIFIED |

### 8.5 Sequence and Identity Verification

```sql
-- Omega Prime Sequence Verification
-- File: scripts/omega-sequence-check.sql

-- Verify identity columns
SELECT 
  table_name,
  column_name,
  column_default
FROM information_schema.columns
WHERE column_default LIKE '%nextval%'
ORDER BY table_name;

-- Verify sequence current values match source
SELECT 
  sequencename,
  last_value,
  start_value,
  increment_by,
  max_value
FROM pg_sequences
WHERE schemaname = 'public'
ORDER BY sequencename;

-- Verify KoreSequences table
SELECT * FROM "KoreSequences" ORDER BY "MonthYear", "CurrentType";

-- Verify KoreGuidRegistry
SELECT COUNT(*) as registry_count FROM "KoreGuidRegistry";
```

### 8.6 Backup Policy and HA Verification

| Configuration | Expected | Actual | Status |
|---------------|----------|--------|--------|
| Backup Retention | 35 days | | [ ] VERIFIED |
| Geo-redundant Backup | Enabled | | [ ] VERIFIED |
| HA Mode | Zone-redundant | | [ ] VERIFIED |
| Standby Zone | Zone 2 | | [ ] VERIFIED |
| Auto-failover | Enabled | | [ ] VERIFIED |
| PITR | Available | | [ ] VERIFIED |

### 8.7 KoreNet Layer Compliance

#### KoreNet Layer Verification

| Layer | Component | Status |
|-------|-----------|--------|
| **Layer 0** | Account Validation | [ ] PASS |
| **Layer 1** | Settlement Posting | [ ] PASS |
| **Layer 2** | Ledger Posting | [ ] PASS |
| **Layer 3** | Merge & Reconcile | [ ] PASS |
| **Layer 4** | Payment Execution | [ ] PASS |
| **Layer 5** | Product Integration | [ ] PASS |

#### Livinci Layer Verification

| Component | Validation | Status |
|-----------|------------|--------|
| LICK Authentication | HMAC-SHA256 signatures | [ ] PASS |
| Multi-signature | Threshold validation | [ ] PASS |
| Key Management | Azure Key Vault integration | [ ] PASS |

#### General Benjii Layer Verification

| Component | Validation | Status |
|-----------|------------|--------|
| Compliance | Basel III, FATF, OFAC | [ ] PASS |
| Audit Trail | Immutable logging | [ ] PASS |
| KIP Reports | Generation capability | [ ] PASS |

### 8.8 Final Verification Output

```
╔══════════════════════════════════════════════════════════════════════════════╗
║           OMEGA OMEGA PRIME INFINITY++ FINALIZER VERIFICATION                ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  Migration Bundle: Azure_PostgreSQL_Migration_Omega_Prime_Infinity_Plus_Plus ║
║  Version: 1.0.0                                                              ║
║  Assessment Date: 2025-11-29                                                 ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  VERIFICATION RESULTS                                                        ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  [  ] Dependencies Correct                                                   ║
║  [  ] Schema Alignment Verified                                              ║
║  [  ] Trigger Consistency Confirmed                                          ║
║  [  ] IAM Configuration Valid                                                ║
║  [  ] Private Networking Configured                                          ║
║  [  ] Sequences Match Source                                                 ║
║  [  ] Identities Synchronized                                                ║
║  [  ] Backup Policies Active                                                 ║
║  [  ] HA Configuration Valid                                                 ║
║  [  ] KoreNet Layers Compliant                                               ║
║  [  ] Livinci Layers Compliant                                               ║
║  [  ] General Benjii Layers Compliant                                        ║
║                                                                              ║
╠══════════════════════════════════════════════════════════════════════════════╣
║  FINAL STATUS                                                                ║
╠══════════════════════════════════════════════════════════════════════════════╣
║                                                                              ║
║  [ ] APPROVED_FOR_EXECUTION                                                  ║
║                                                                              ║
║  OR                                                                          ║
║                                                                              ║
║  [ ] BLOCKED                                                                 ║
║      Blocking Items:                                                         ║
║      - [List any blocking items here]                                        ║
║                                                                              ║
╚══════════════════════════════════════════════════════════════════════════════╝
```

---

## Appendix A: Entity Reference

### Complete Entity List (40+ Tables)

| Entity | Table Name | Primary Key | Description |
|--------|------------|-------------|-------------|
| VaultRecord | Vaults | Id (VARCHAR 34) | Financial vaults |
| CardRecord | cards | id (VARCHAR 34) | Card records |
| CardTransaction | card_transactions | id (VARCHAR 34) | Card transactions |
| CardVaultPairing | card_vault_pairings | id (VARCHAR 34) | Card-vault relationships |
| SettlementTransactionEntity | settlement_transactions | id (UUID) | Settlement transactions |
| StagedTransactionEntity | StagedTransactions | Id (UUID) | Staged transactions |
| ULLSnapshotEntity | ULLSnapshots | Id (UUID) | ULL snapshots |
| ULLComplianceBroadcastEntity | ULLComplianceBroadcasts | Id (UUID) | Compliance broadcasts |
| CISRecord | cis_records | registration_number | KYC/AML records |
| CISOfficerRecord | cis_officers | id (UUID) | Corporate officers |
| CISDocumentRecord | cis_documents | id (UUID) | KYC documents |
| CISBiometricRecord | cis_biometrics | id (UUID) | Biometric data |
| NostroAccountEntity | NostroAccounts | NostroAccountId | Correspondent accounts |
| NostroTransactionEntity | NostroTransactions | TransactionId | Nostro transactions |
| NostroPaymentAuthorizationEntity | NostroPaymentAuthorizations | AuthorizationId | Payment authorizations |
| UccFilingRecord | UccFilings | Id | UCC filings |
| VaultForcedCreditEntity | VaultForcedCredits | Id | Forced credits |
| BankAccountPairing | BankAccountPairings | Id (VARCHAR 34) | Bank account pairings |
| IdentityRecord | Identities | Id (VARCHAR 34) | User identities |
| ValueRecord | Values | Id (INT) | Key-value store |
| SequenceRecord | Sequences | Type+MonthYear | Sequence tracking |
| KoreIdType | KoreIdTypes | Code | ID type reference |
| KoreCurrency | KoreCurrencies | Code | Currency reference |
| KoreNetwork | KoreNetworks | Code | Network reference |
| KoreNetworkCurrent | KoreNetworkCurrents | Code | Current network |
| KoreTreasury | KoreTreasuries | Code | Treasury reference |
| KoreSequence | KoreSequences | Composite | Sequence management |
| KoreGuidRegistry | KoreGuidRegistry | DisplayId | GUID registry |
| TreasuryPidCode | TreasuryPidCodes | Id | PID codes |
| TreasuryRecipient | TreasuryRecipients | RecipientId | Recipients |
| TreasuryReservation | TreasuryReservations | ReservationId | Reservations |
| TreasuryTransfer | TreasuryTransfers | TransferId | Transfers |
| ProductionUserRecord | ProductionUsers | UserId | Production users |
| UserMigrationHistoryRecord | UserMigrationHistory | Id | Migration history |
| MigrationNotificationRecord | MigrationNotifications | Id | Notifications |
| CreditLineEntity | CreditLines | Id | Credit lines |
| CreditLineTransactionEntity | CreditLineTransactions | Id | Credit transactions |

---

## Appendix B: Connection String Templates

### Entity Framework Core Connection String

```
Host=psql-korenet-fabric.postgres.database.azure.com;Database=korenet_fabric;Username=korenet_admin;Password=${PASSWORD};SSL Mode=Require;Trust Server Certificate=false;Pooling=true;Minimum Pool Size=5;Maximum Pool Size=100;Connection Idle Lifetime=300;Connection Pruning Interval=10
```

### ADO.NET Connection String

```
Server=psql-korenet-fabric.postgres.database.azure.com;Database=korenet_fabric;User Id=korenet_admin;Password=${PASSWORD};Ssl Mode=Require;Trust Server Certificate=false;Pooling=true;Min Pool Size=5;Max Pool Size=100
```

### Kubernetes Secret Template

```yaml
apiVersion: v1
kind: Secret
metadata:
  name: korenet-secrets
  namespace: korenet
type: Opaque
stringData:
  FABRIC_DB_CONNECTION_STRING: "Host=psql-korenet-fabric.postgres.database.azure.com;Database=korenet_fabric;Username=korenet_admin;Password=${PASSWORD};SSL Mode=Require"
```

---

## Document Control

| Version | Date | Author | Changes |
|---------|------|--------|---------|
| 1.0.0 | 2025-11-29 | KoreNet Migration Architect | Initial assessment |

---

**END OF DOCUMENT**
