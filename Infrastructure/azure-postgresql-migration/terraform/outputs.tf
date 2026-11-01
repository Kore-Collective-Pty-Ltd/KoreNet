# -----------------------------------------------------------------------------
# PostgreSQL Server Outputs
# -----------------------------------------------------------------------------
output "pg_fqdn" {
  description = "Fully qualified domain name of the PostgreSQL server"
  value       = azurerm_postgresql_flexible_server.pg.fqdn
}

output "pg_server_id" {
  description = "Resource ID of the PostgreSQL server"
  value       = azurerm_postgresql_flexible_server.pg.id
}

output "pg_server_name" {
  description = "Name of the PostgreSQL server"
  value       = azurerm_postgresql_flexible_server.pg.name
}

output "pg_admin_login" {
  description = "Administrator login for the PostgreSQL server"
  value       = azurerm_postgresql_flexible_server.pg.administrator_login
  sensitive   = true
}

output "pg_version" {
  description = "PostgreSQL version"
  value       = azurerm_postgresql_flexible_server.pg.version
}

output "pg_sku" {
  description = "SKU of the PostgreSQL server"
  value       = azurerm_postgresql_flexible_server.pg.sku_name
}

output "pg_storage_mb" {
  description = "Storage size in MB"
  value       = azurerm_postgresql_flexible_server.pg.storage_mb
}

# -----------------------------------------------------------------------------
# Database Outputs
# -----------------------------------------------------------------------------
output "database_name" {
  description = "Name of the created database"
  value       = azurerm_postgresql_flexible_server_database.db.name
}

output "database_id" {
  description = "Resource ID of the database"
  value       = azurerm_postgresql_flexible_server_database.db.id
}

# -----------------------------------------------------------------------------
# Connection Strings
# -----------------------------------------------------------------------------
output "connection_string_psql" {
  description = "psql connection command"
  value       = "psql \"host=${azurerm_postgresql_flexible_server.pg.fqdn} port=5432 dbname=${var.database_name} user=${var.pg_admin} sslmode=require\""
  sensitive   = true
}

output "connection_string_jdbc" {
  description = "JDBC connection string"
  value       = "jdbc:postgresql://${azurerm_postgresql_flexible_server.pg.fqdn}:5432/${var.database_name}?sslmode=require"
}

output "connection_string_dotnet" {
  description = ".NET connection string"
  value       = "Host=${azurerm_postgresql_flexible_server.pg.fqdn};Database=${var.database_name};Username=${var.pg_admin};Password=<password>;SSLMode=Require"
  sensitive   = true
}

output "connection_string_python" {
  description = "Python/SQLAlchemy connection string"
  value       = "postgresql://${var.pg_admin}:<password>@${azurerm_postgresql_flexible_server.pg.fqdn}:5432/${var.database_name}?sslmode=require"
  sensitive   = true
}

# -----------------------------------------------------------------------------
# Resource Group Outputs
# -----------------------------------------------------------------------------
output "resource_group_name" {
  description = "Name of the resource group"
  value       = azurerm_resource_group.rg.name
}

output "resource_group_id" {
  description = "Resource ID of the resource group"
  value       = azurerm_resource_group.rg.id
}

output "resource_group_location" {
  description = "Location of the resource group"
  value       = azurerm_resource_group.rg.location
}

# -----------------------------------------------------------------------------
# Networking Outputs
# -----------------------------------------------------------------------------
output "vnet_id" {
  description = "Resource ID of the VNet (if private networking enabled)"
  value       = var.enable_private_networking ? azurerm_virtual_network.vnet[0].id : null
}

output "vnet_name" {
  description = "Name of the VNet (if private networking enabled)"
  value       = var.enable_private_networking ? azurerm_virtual_network.vnet[0].name : null
}

output "subnet_id" {
  description = "Resource ID of the PostgreSQL subnet (if private networking enabled)"
  value       = var.enable_private_networking ? azurerm_subnet.pg_subnet[0].id : null
}

output "private_dns_zone_id" {
  description = "Resource ID of the private DNS zone (if private networking enabled)"
  value       = var.enable_private_networking ? azurerm_private_dns_zone.pg_dns[0].id : null
}

# -----------------------------------------------------------------------------
# DMS Outputs
# -----------------------------------------------------------------------------
output "dms_service_id" {
  description = "Resource ID of the DMS service (if enabled)"
  value       = var.enable_dms ? azurerm_database_migration_service.dms[0].id : null
}

output "dms_service_name" {
  description = "Name of the DMS service (if enabled)"
  value       = var.enable_dms ? azurerm_database_migration_service.dms[0].name : null
}

output "dms_project_id" {
  description = "Resource ID of the DMS project (if enabled)"
  value       = var.enable_dms ? azurerm_database_migration_project.dms_project[0].id : null
}

output "dms_project_name" {
  description = "Name of the DMS project (if enabled)"
  value       = var.enable_dms ? azurerm_database_migration_project.dms_project[0].name : null
}

output "dms_resource_group" {
  description = "Resource group for DMS (if enabled)"
  value       = var.enable_dms ? azurerm_resource_group.dms_rg[0].name : null
}

# -----------------------------------------------------------------------------
# Key Vault Outputs
# -----------------------------------------------------------------------------
output "key_vault_id" {
  description = "Resource ID of the Key Vault (if enabled)"
  value       = var.enable_key_vault ? azurerm_key_vault.kv[0].id : null
}

output "key_vault_name" {
  description = "Name of the Key Vault (if enabled)"
  value       = var.enable_key_vault ? azurerm_key_vault.kv[0].name : null
}

output "key_vault_uri" {
  description = "URI of the Key Vault (if enabled)"
  value       = var.enable_key_vault ? azurerm_key_vault.kv[0].vault_uri : null
}

# -----------------------------------------------------------------------------
# Monitoring Outputs
# -----------------------------------------------------------------------------
output "log_analytics_workspace_id" {
  description = "Resource ID of the Log Analytics workspace (if monitoring enabled)"
  value       = var.enable_monitoring ? azurerm_log_analytics_workspace.law[0].id : null
}

output "log_analytics_workspace_name" {
  description = "Name of the Log Analytics workspace (if monitoring enabled)"
  value       = var.enable_monitoring ? azurerm_log_analytics_workspace.law[0].name : null
}

output "log_analytics_workspace_primary_key" {
  description = "Primary key of the Log Analytics workspace (if monitoring enabled)"
  value       = var.enable_monitoring ? azurerm_log_analytics_workspace.law[0].primary_shared_key : null
  sensitive   = true
}

# -----------------------------------------------------------------------------
# Summary Output
# -----------------------------------------------------------------------------
output "migration_summary" {
  description = "Summary of migration resources"
  value = {
    postgresql = {
      fqdn     = azurerm_postgresql_flexible_server.pg.fqdn
      version  = azurerm_postgresql_flexible_server.pg.version
      sku      = azurerm_postgresql_flexible_server.pg.sku_name
      database = azurerm_postgresql_flexible_server_database.db.name
    }
    networking = {
      private_networking_enabled = var.enable_private_networking
      vnet_name                  = var.enable_private_networking ? azurerm_virtual_network.vnet[0].name : "N/A"
    }
    dms = {
      enabled      = var.enable_dms
      service_name = var.enable_dms ? azurerm_database_migration_service.dms[0].name : "N/A"
      project_name = var.enable_dms ? azurerm_database_migration_project.dms_project[0].name : "N/A"
    }
    key_vault = {
      enabled = var.enable_key_vault
      name    = var.enable_key_vault ? azurerm_key_vault.kv[0].name : "N/A"
    }
    monitoring = {
      enabled        = var.enable_monitoring
      workspace_name = var.enable_monitoring ? azurerm_log_analytics_workspace.law[0].name : "N/A"
    }
  }
}
