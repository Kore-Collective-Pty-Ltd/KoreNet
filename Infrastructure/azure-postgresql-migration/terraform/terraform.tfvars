# KoreNet Azure PostgreSQL Migration Infrastructure
# Production Configuration

# Resource Group
rg_name  = "korenet-pg-migration"
location = "westeurope"

# PostgreSQL Flexible Server Configuration
pg_name            = "korenet-pg-flex-migration"
pg_version         = "16"
pg_admin           = "pgadmin"
# Note: Password will be provided via environment variable TF_VAR_pg_admin_password
sku_name           = "GP_Standard_D4s_v3"
storage_mb         = 131072  # 128 GB
backup_retention_days = 14
geo_redundant_backup  = true
ha_mode            = "Disabled"

# Database Configuration
database_name = "korenet"
database_charset = "UTF8"
database_collation = "en_US.utf8"

# Networking - Enable private networking
enable_private_networking = true
vnet_address_space        = "10.100.0.0/16"
subnet_address_prefix     = "10.100.1.0/24"

# Azure Database Migration Service
enable_dms                = true
dms_sku_name              = "Standard_4vCores"
dms_vnet_address_space    = "10.101.0.0/16"
dms_subnet_address_prefix = "10.101.1.0/24"
project_name              = "korenet-pg-migration"

# Key Vault Integration
enable_key_vault = true

# Monitoring
enable_monitoring  = true
log_retention_days = 30

# Common Tags
common_tags = {
  Environment = "production"
  Project     = "KoreNet"
  Component   = "PostgreSQL-Migration"
  ManagedBy   = "Terraform"
  Owner       = "bryan@korechain.cloud"
}
