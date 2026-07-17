# Azure PostgreSQL Flexible Server Module for KoreNet Fabric.Data
# This module provisions a production-ready Azure PostgreSQL Flexible Server
# with zone-redundant HA, private networking, and optimized configuration.

terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
  }
}

# Local values for resource naming
locals {
  server_name = var.server_name != "" ? var.server_name : "psql-korenet-fabric-${var.environment}"
  tags = merge(var.tags, {
    Environment = var.environment
    Application = "KoreNet"
    Component   = "FabricData"
    ManagedBy   = "Terraform"
  })
}

# PostgreSQL Flexible Server
resource "azurerm_postgresql_flexible_server" "korenet_fabric" {
  name                   = local.server_name
  resource_group_name    = var.resource_group_name
  location               = var.location
  version                = var.postgresql_version
  
  administrator_login    = var.administrator_login
  administrator_password = var.administrator_password
  
  zone                   = var.availability_zone
  
  storage_mb             = var.storage_mb
  
  sku_name               = var.sku_name
  
  backup_retention_days        = var.backup_retention_days
  geo_redundant_backup_enabled = var.geo_redundant_backup_enabled
  
  dynamic "high_availability" {
    for_each = var.high_availability_enabled ? [1] : []
    content {
      mode                      = "ZoneRedundant"
      standby_availability_zone = var.standby_availability_zone
    }
  }
  
  maintenance_window {
    day_of_week  = var.maintenance_window_day
    start_hour   = var.maintenance_window_hour
    start_minute = var.maintenance_window_minute
  }
  
  # Private networking (if delegated subnet provided)
  delegated_subnet_id = var.delegated_subnet_id
  private_dns_zone_id = var.private_dns_zone_id
  
  tags = local.tags
  
  lifecycle {
    prevent_destroy = true
    ignore_changes = [
      administrator_password,
      zone
    ]
  }
}

# PostgreSQL Database
resource "azurerm_postgresql_flexible_server_database" "korenet_fabric_db" {
  name      = var.database_name
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  collation = "en_US.utf8"
  charset   = "UTF8"
}

# Server Parameters - Performance Tuning
resource "azurerm_postgresql_flexible_server_configuration" "shared_buffers" {
  name      = "shared_buffers"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.shared_buffers
}

resource "azurerm_postgresql_flexible_server_configuration" "work_mem" {
  name      = "work_mem"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.work_mem
}

resource "azurerm_postgresql_flexible_server_configuration" "maintenance_work_mem" {
  name      = "maintenance_work_mem"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.maintenance_work_mem
}

resource "azurerm_postgresql_flexible_server_configuration" "effective_cache_size" {
  name      = "effective_cache_size"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.effective_cache_size
}

resource "azurerm_postgresql_flexible_server_configuration" "max_connections" {
  name      = "max_connections"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.max_connections
}

# WAL Configuration
resource "azurerm_postgresql_flexible_server_configuration" "wal_buffers" {
  name      = "wal_buffers"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.wal_buffers
}

resource "azurerm_postgresql_flexible_server_configuration" "max_wal_size" {
  name      = "max_wal_size"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.max_wal_size
}

# Autovacuum Settings
resource "azurerm_postgresql_flexible_server_configuration" "autovacuum" {
  name      = "autovacuum"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "autovacuum_max_workers" {
  name      = "autovacuum_max_workers"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.autovacuum_max_workers
}

resource "azurerm_postgresql_flexible_server_configuration" "autovacuum_naptime" {
  name      = "autovacuum_naptime"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.autovacuum_naptime
}

# Logging Configuration
resource "azurerm_postgresql_flexible_server_configuration" "log_statement" {
  name      = "log_statement"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.log_statement
}

resource "azurerm_postgresql_flexible_server_configuration" "log_min_duration_statement" {
  name      = "log_min_duration_statement"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.log_min_duration_statement
}

# Timezone
resource "azurerm_postgresql_flexible_server_configuration" "timezone" {
  name      = "timezone"
  server_id = azurerm_postgresql_flexible_server.korenet_fabric.id
  value     = var.timezone
}

# Firewall Rules (only if not using private endpoint)
resource "azurerm_postgresql_flexible_server_firewall_rule" "allow_azure_services" {
  count            = var.allow_azure_services && var.delegated_subnet_id == null ? 1 : 0
  name             = "AllowAzureServices"
  server_id        = azurerm_postgresql_flexible_server.korenet_fabric.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}

resource "azurerm_postgresql_flexible_server_firewall_rule" "allowed_ips" {
  for_each         = var.delegated_subnet_id == null ? var.allowed_ip_ranges : {}
  name             = each.key
  server_id        = azurerm_postgresql_flexible_server.korenet_fabric.id
  start_ip_address = each.value.start_ip
  end_ip_address   = each.value.end_ip
}

# Azure AD Administrator (optional)
resource "azurerm_postgresql_flexible_server_active_directory_administrator" "aad_admin" {
  count               = var.aad_admin_object_id != "" ? 1 : 0
  server_name         = azurerm_postgresql_flexible_server.korenet_fabric.name
  resource_group_name = var.resource_group_name
  tenant_id           = var.aad_admin_tenant_id
  object_id           = var.aad_admin_object_id
  principal_name      = var.aad_admin_principal_name
  principal_type      = var.aad_admin_principal_type
}
