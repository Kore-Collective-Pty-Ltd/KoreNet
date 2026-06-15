# Azure PostgreSQL Flexible Server Module

This Terraform module provisions an Azure PostgreSQL Flexible Server optimized for KoreNet Fabric.Data workloads.

## Features

- Zone-redundant high availability
- Geo-redundant backups
- Private endpoint support
- Optimized performance parameters for financial transaction processing
- Azure AD authentication support
- Comprehensive logging and monitoring

## Usage

### Basic Usage (Public Access)

```hcl
module "postgresql" {
  source = "./modules/postgresql-flexible"

  resource_group_name    = "rg-korenet-database"
  location               = "southafricanorth"
  administrator_password = var.postgresql_admin_password
  
  environment = "production"
}
```

### With Private Endpoint

```hcl
module "postgresql" {
  source = "./modules/postgresql-flexible"

  resource_group_name    = "rg-korenet-database"
  location               = "southafricanorth"
  administrator_password = var.postgresql_admin_password
  
  delegated_subnet_id = azurerm_subnet.postgresql.id
  private_dns_zone_id = azurerm_private_dns_zone.postgresql.id
  
  environment = "production"
}
```

### With Custom Configuration

```hcl
module "postgresql" {
  source = "./modules/postgresql-flexible"

  resource_group_name    = "rg-korenet-database"
  location               = "southafricanorth"
  administrator_password = var.postgresql_admin_password
  
  # Custom SKU
  sku_name   = "GP_Standard_D16ds_v5"
  storage_mb = 524288  # 512 GB
  
  # Custom performance parameters
  max_connections      = "400"
  shared_buffers       = "4194304"  # 16GB
  effective_cache_size = "12582912" # 48GB
  
  # Backup configuration
  backup_retention_days        = 35
  geo_redundant_backup_enabled = true
  
  # High availability
  high_availability_enabled = true
  availability_zone         = "1"
  standby_availability_zone = "2"
  
  environment = "production"
  
  tags = {
    CostCenter = "Finance"
    Owner      = "Platform Team"
  }
}
```

## Requirements

| Name | Version |
|------|---------|
| terraform | >= 1.0 |
| azurerm | ~> 3.0 |

## Inputs

| Name | Description | Type | Default | Required |
|------|-------------|------|---------|:--------:|
| resource_group_name | Name of the resource group | `string` | n/a | yes |
| administrator_password | Administrator password | `string` | n/a | yes |
| location | Azure region | `string` | `"southafricanorth"` | no |
| environment | Environment name | `string` | `"production"` | no |
| sku_name | SKU name | `string` | `"GP_Standard_D8ds_v5"` | no |
| storage_mb | Storage size in MB | `number` | `262144` | no |
| high_availability_enabled | Enable HA | `bool` | `true` | no |
| backup_retention_days | Backup retention | `number` | `35` | no |

See `variables.tf` for the complete list of inputs.

## Outputs

| Name | Description |
|------|-------------|
| server_id | PostgreSQL server ID |
| server_fqdn | Server FQDN |
| connection_string | Connection string template |
| ef_core_connection_string | EF Core connection string template |

## SKU Recommendations

| Workload | SKU | vCores | Memory | Use Case |
|----------|-----|--------|--------|----------|
| Development | B_Standard_B2s | 2 | 4 GB | Testing |
| Staging | GP_Standard_D4ds_v5 | 4 | 16 GB | Pre-production |
| Production | GP_Standard_D8ds_v5 | 8 | 32 GB | Standard production |
| High-load | GP_Standard_D16ds_v5 | 16 | 64 GB | High transaction volume |

## Security Considerations

1. **Network Security**: Use private endpoints for production deployments
2. **Authentication**: Enable Azure AD authentication for enhanced security
3. **Encryption**: TLS 1.2+ is enforced by default
4. **Secrets**: Store admin password in Azure Key Vault

## Migration from Kubernetes PostgreSQL

When migrating from the existing Kubernetes PostgreSQL deployment:

1. Use Azure DMS for online migration with minimal downtime
2. Update connection strings in Azure Key Vault (koreconfigsa)
3. Update Kubernetes secrets with new connection string
4. Perform rolling restart of dependent services

See the migration documentation at `docs/azure-postgresql-migration/AZURE_POSTGRESQL_MIGRATION_ASSESSMENT.md`
