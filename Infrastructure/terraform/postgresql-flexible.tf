# Azure PostgreSQL Flexible Server for KoreNet Fabric.Data
# This configuration provisions the production PostgreSQL database

module "postgresql_fabric" {
  source = "./modules/postgresql-flexible"

  resource_group_name    = "korenetprod"
  location               = "southafricanorth"
  administrator_login    = "korenet_admin"
  administrator_password = var.postgresql_admin_password

  server_name   = "psql-korenet-fabric"
  database_name = "korenet_fabric"
  environment   = "production"

  # Server Configuration
  postgresql_version = "16"
  sku_name           = "GP_Standard_D8ds_v5"
  storage_mb         = 262144  # 256 GB

  # High Availability
  high_availability_enabled = true
  availability_zone         = "1"
  standby_availability_zone = "2"

  # Backup Configuration
  backup_retention_days        = 35
  geo_redundant_backup_enabled = true

  # Maintenance Window (Sunday 2:00 AM UTC)
  maintenance_window_day    = 0
  maintenance_window_hour   = 2
  maintenance_window_minute = 0

  # Network Configuration - Private Endpoint
  delegated_subnet_id = var.postgresql_subnet_id
  private_dns_zone_id = var.postgresql_private_dns_zone_id

  # Performance Parameters (optimized for 8 vCores, 32GB RAM)
  shared_buffers       = "2097152"   # 8GB (8KB pages)
  work_mem             = "262144"    # 256MB
  maintenance_work_mem = "1048576"   # 1GB
  effective_cache_size = "6291456"   # 24GB (8KB pages)
  max_connections      = "200"

  # WAL Configuration
  wal_buffers  = "8192"  # 64MB
  max_wal_size = "4096"  # 4GB

  # Autovacuum
  autovacuum_max_workers = "4"
  autovacuum_naptime     = "30"

  # Logging
  log_statement              = "ddl"
  log_min_duration_statement = "1000"
  timezone                   = "UTC"

  # Azure AD Authentication (optional)
  aad_admin_object_id      = var.aad_admin_object_id
  aad_admin_tenant_id      = var.aad_admin_tenant_id
  aad_admin_principal_name = var.aad_admin_principal_name
  aad_admin_principal_type = "User"

  tags = {
    Project     = "KoreNet"
    Component   = "FabricData"
    CostCenter  = "Infrastructure"
    Owner       = "Platform Team"
    Compliance  = "SOC2"
  }
}

# Variables for PostgreSQL configuration
variable "postgresql_admin_password" {
  description = "Administrator password for PostgreSQL (stored in Azure Key Vault)"
  type        = string
  sensitive   = true
}

variable "postgresql_subnet_id" {
  description = "Subnet ID for PostgreSQL private endpoint"
  type        = string
  default     = null
}

variable "postgresql_private_dns_zone_id" {
  description = "Private DNS zone ID for PostgreSQL"
  type        = string
  default     = null
}

variable "aad_admin_object_id" {
  description = "Azure AD admin object ID"
  type        = string
  default     = ""
}

variable "aad_admin_tenant_id" {
  description = "Azure AD tenant ID"
  type        = string
  default     = ""
}

variable "aad_admin_principal_name" {
  description = "Azure AD admin principal name"
  type        = string
  default     = ""
}

# Outputs
output "postgresql_server_fqdn" {
  description = "PostgreSQL server FQDN"
  value       = module.postgresql_fabric.server_fqdn
}

output "postgresql_connection_string" {
  description = "PostgreSQL connection string template"
  value       = module.postgresql_fabric.connection_string
}

output "postgresql_ef_core_connection_string" {
  description = "Entity Framework Core connection string template"
  value       = module.postgresql_fabric.ef_core_connection_string
}
