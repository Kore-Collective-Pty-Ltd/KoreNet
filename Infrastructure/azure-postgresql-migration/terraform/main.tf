terraform {
  required_version = ">= 1.0.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~>3.0"
    }
  }

  # Backend configuration - using local state for initial deployment
  # Uncomment and configure for remote state:
  # backend "azurerm" {
  #   resource_group_name  = "terraform-state-rg"
  #   storage_account_name = "tfstatekorenet"
  #   container_name       = "tfstate"
  #   key                  = "postgresql-migration.tfstate"
  # }
}

provider "azurerm" {
  features {
    resource_group {
      prevent_deletion_if_contains_resources = false
    }
    key_vault {
      purge_soft_delete_on_destroy    = false
      recover_soft_deleted_key_vaults = true
    }
  }
}

# -----------------------------------------------------------------------------
# Resource Group
# -----------------------------------------------------------------------------
resource "azurerm_resource_group" "rg" {
  name     = var.rg_name
  location = var.location

  tags = merge(var.common_tags, {
    Purpose = "PostgreSQL Migration"
  })
}

# -----------------------------------------------------------------------------
# Virtual Network (Optional - for private access)
# -----------------------------------------------------------------------------
resource "azurerm_virtual_network" "vnet" {
  count               = var.enable_private_networking ? 1 : 0
  name                = "${var.pg_name}-vnet"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  address_space       = [var.vnet_address_space]

  tags = var.common_tags
}

resource "azurerm_subnet" "pg_subnet" {
  count                = var.enable_private_networking ? 1 : 0
  name                 = "${var.pg_name}-subnet"
  resource_group_name  = azurerm_resource_group.rg.name
  virtual_network_name = azurerm_virtual_network.vnet[0].name
  address_prefixes     = [var.subnet_address_prefix]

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

resource "azurerm_private_dns_zone" "pg_dns" {
  count               = var.enable_private_networking ? 1 : 0
  name                = "${var.pg_name}.private.postgres.database.azure.com"
  resource_group_name = azurerm_resource_group.rg.name

  tags = var.common_tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "pg_dns_link" {
  count                 = var.enable_private_networking ? 1 : 0
  name                  = "${var.pg_name}-dns-link"
  resource_group_name   = azurerm_resource_group.rg.name
  private_dns_zone_name = azurerm_private_dns_zone.pg_dns[0].name
  virtual_network_id    = azurerm_virtual_network.vnet[0].id
  registration_enabled  = false

  tags = var.common_tags
}

# -----------------------------------------------------------------------------
# Azure PostgreSQL Flexible Server
# -----------------------------------------------------------------------------
resource "azurerm_postgresql_flexible_server" "pg" {
  name                = var.pg_name
  resource_group_name = azurerm_resource_group.rg.name
  location            = azurerm_resource_group.rg.location
  version             = var.pg_version

  administrator_login    = var.pg_admin
  administrator_password = var.pg_admin_password

  sku_name   = var.sku_name
  storage_mb = var.storage_mb
  zone       = var.availability_zone

  backup_retention_days        = var.backup_retention_days
  geo_redundant_backup_enabled = var.geo_redundant_backup

  # Private networking configuration
  delegated_subnet_id           = var.enable_private_networking ? azurerm_subnet.pg_subnet[0].id : null
  private_dns_zone_id           = var.enable_private_networking ? azurerm_private_dns_zone.pg_dns[0].id : null
  public_network_access_enabled = var.enable_private_networking ? false : true

  dynamic "high_availability" {
    for_each = var.ha_mode != "Disabled" ? [1] : []
    content {
      mode                      = var.ha_mode
      standby_availability_zone = var.standby_availability_zone
    }
  }

  maintenance_window {
    day_of_week  = var.maintenance_window_day
    start_hour   = var.maintenance_window_hour
    start_minute = var.maintenance_window_minute
  }

  tags = merge(var.common_tags, {
    Environment = var.environment
    ManagedBy   = "Terraform"
  })

  depends_on = [
    azurerm_private_dns_zone_virtual_network_link.pg_dns_link
  ]
}

# -----------------------------------------------------------------------------
# PostgreSQL Server Configuration
# -----------------------------------------------------------------------------
resource "azurerm_postgresql_flexible_server_configuration" "wal_level" {
  name      = "wal_level"
  server_id = azurerm_postgresql_flexible_server.pg.id
  value     = "logical"
}

resource "azurerm_postgresql_flexible_server_configuration" "max_replication_slots" {
  name      = "max_replication_slots"
  server_id = azurerm_postgresql_flexible_server.pg.id
  value     = var.max_replication_slots
}

resource "azurerm_postgresql_flexible_server_configuration" "max_wal_senders" {
  name      = "max_wal_senders"
  server_id = azurerm_postgresql_flexible_server.pg.id
  value     = var.max_wal_senders
}

resource "azurerm_postgresql_flexible_server_configuration" "shared_preload_libraries" {
  name      = "shared_preload_libraries"
  server_id = azurerm_postgresql_flexible_server.pg.id
  value     = "pg_stat_statements,pgaudit"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_checkpoints" {
  name      = "log_checkpoints"
  server_id = azurerm_postgresql_flexible_server.pg.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_connections" {
  name      = "log_connections"
  server_id = azurerm_postgresql_flexible_server.pg.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_disconnections" {
  name      = "log_disconnections"
  server_id = azurerm_postgresql_flexible_server.pg.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_duration" {
  name      = "log_duration"
  server_id = azurerm_postgresql_flexible_server.pg.id
  value     = "on"
}

# -----------------------------------------------------------------------------
# PostgreSQL Firewall Rules (for public access)
# -----------------------------------------------------------------------------
resource "azurerm_postgresql_flexible_server_firewall_rule" "allow_azure_services" {
  count            = var.enable_private_networking ? 0 : 1
  name             = "AllowAzureServices"
  server_id        = azurerm_postgresql_flexible_server.pg.id
  start_ip_address = "0.0.0.0"
  end_ip_address   = "0.0.0.0"
}

resource "azurerm_postgresql_flexible_server_firewall_rule" "allowed_ips" {
  for_each         = var.enable_private_networking ? {} : var.allowed_ip_ranges
  name             = each.key
  server_id        = azurerm_postgresql_flexible_server.pg.id
  start_ip_address = each.value.start
  end_ip_address   = each.value.end
}

# -----------------------------------------------------------------------------
# PostgreSQL Database
# -----------------------------------------------------------------------------
resource "azurerm_postgresql_flexible_server_database" "db" {
  name      = var.database_name
  server_id = azurerm_postgresql_flexible_server.pg.id
  charset   = var.database_charset
  collation = var.database_collation
}

# -----------------------------------------------------------------------------
# Azure Database Migration Service (DMS)
# -----------------------------------------------------------------------------
resource "azurerm_resource_group" "dms_rg" {
  count    = var.enable_dms ? 1 : 0
  name     = "${var.rg_name}-dms"
  location = var.location

  tags = merge(var.common_tags, {
    Purpose = "Database Migration Service"
  })
}

resource "azurerm_virtual_network" "dms_vnet" {
  count               = var.enable_dms ? 1 : 0
  name                = "${var.project_name}-dms-vnet"
  location            = azurerm_resource_group.dms_rg[0].location
  resource_group_name = azurerm_resource_group.dms_rg[0].name
  address_space       = [var.dms_vnet_address_space]

  tags = var.common_tags
}

resource "azurerm_subnet" "dms_subnet" {
  count                = var.enable_dms ? 1 : 0
  name                 = "${var.project_name}-dms-subnet"
  resource_group_name  = azurerm_resource_group.dms_rg[0].name
  virtual_network_name = azurerm_virtual_network.dms_vnet[0].name
  address_prefixes     = [var.dms_subnet_address_prefix]
}

resource "azurerm_database_migration_service" "dms" {
  count               = var.enable_dms ? 1 : 0
  name                = "${var.project_name}-dms"
  location            = azurerm_resource_group.dms_rg[0].location
  resource_group_name = azurerm_resource_group.dms_rg[0].name
  subnet_id           = azurerm_subnet.dms_subnet[0].id
  sku_name            = var.dms_sku_name

  tags = merge(var.common_tags, {
    Purpose = "PostgreSQL Migration"
  })
}

resource "azurerm_database_migration_project" "dms_project" {
  count               = var.enable_dms ? 1 : 0
  name                = var.project_name
  service_name        = azurerm_database_migration_service.dms[0].name
  resource_group_name = azurerm_resource_group.dms_rg[0].name
  location            = azurerm_resource_group.dms_rg[0].location
  source_platform     = "PostgreSql"
  target_platform     = "AzureDbForPostgreSql"

  tags = var.common_tags
}

# -----------------------------------------------------------------------------
# Azure Key Vault for Secrets
# -----------------------------------------------------------------------------
resource "azurerm_key_vault" "kv" {
  count                       = var.enable_key_vault ? 1 : 0
  name                        = "korenet-pgmig-kv2"
  location                    = azurerm_resource_group.rg.location
  resource_group_name         = azurerm_resource_group.rg.name
  tenant_id                   = data.azurerm_client_config.current.tenant_id
  sku_name                    = "standard"
  soft_delete_retention_days  = 90
  purge_protection_enabled    = true
  enable_rbac_authorization   = true

  network_acls {
    default_action = "Allow"
    bypass         = "AzureServices"
  }

  tags = var.common_tags
}

data "azurerm_client_config" "current" {}

resource "azurerm_key_vault_secret" "pg_admin_password" {
  count        = var.enable_key_vault ? 1 : 0
  name         = "pg-admin-password"
  value        = var.pg_admin_password
  key_vault_id = azurerm_key_vault.kv[0].id

  depends_on = [
    azurerm_role_assignment.kv_admin
  ]
}

resource "azurerm_key_vault_secret" "pg_connection_string" {
  count        = var.enable_key_vault ? 1 : 0
  name         = "pg-connection-string"
  value        = "Host=${azurerm_postgresql_flexible_server.pg.fqdn};Database=${var.database_name};Username=${var.pg_admin};Password=${var.pg_admin_password};SSLMode=Require"
  key_vault_id = azurerm_key_vault.kv[0].id

  depends_on = [
    azurerm_role_assignment.kv_admin
  ]
}

resource "azurerm_role_assignment" "kv_admin" {
  count                = var.enable_key_vault ? 1 : 0
  scope                = azurerm_key_vault.kv[0].id
  role_definition_name = "Key Vault Secrets Officer"
  principal_id         = data.azurerm_client_config.current.object_id
}

# -----------------------------------------------------------------------------
# Log Analytics Workspace for Monitoring
# -----------------------------------------------------------------------------
resource "azurerm_log_analytics_workspace" "law" {
  count               = var.enable_monitoring ? 1 : 0
  name                = "${var.pg_name}-law"
  location            = azurerm_resource_group.rg.location
  resource_group_name = azurerm_resource_group.rg.name
  sku                 = "PerGB2018"
  retention_in_days   = var.log_retention_days

  tags = var.common_tags
}

resource "azurerm_monitor_diagnostic_setting" "pg_diagnostics" {
  count                      = var.enable_monitoring ? 1 : 0
  name                       = "${var.pg_name}-diagnostics"
  target_resource_id         = azurerm_postgresql_flexible_server.pg.id
  log_analytics_workspace_id = azurerm_log_analytics_workspace.law[0].id

  enabled_log {
    category = "PostgreSQLLogs"
  }

  metric {
    category = "AllMetrics"
    enabled  = true
  }
}

# -----------------------------------------------------------------------------
# Alerts
# -----------------------------------------------------------------------------
resource "azurerm_monitor_metric_alert" "cpu_alert" {
  count               = var.enable_monitoring && var.alert_action_group_id != null ? 1 : 0
  name                = "${var.pg_name}-cpu-alert"
  resource_group_name = azurerm_resource_group.rg.name
  scopes              = [azurerm_postgresql_flexible_server.pg.id]
  description         = "Alert when CPU usage exceeds threshold"
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"

  criteria {
    metric_namespace = "Microsoft.DBforPostgreSQL/flexibleServers"
    metric_name      = "cpu_percent"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = var.cpu_alert_threshold
  }

  action {
    action_group_id = var.alert_action_group_id
  }

  tags = var.common_tags
}

resource "azurerm_monitor_metric_alert" "storage_alert" {
  count               = var.enable_monitoring && var.alert_action_group_id != null ? 1 : 0
  name                = "${var.pg_name}-storage-alert"
  resource_group_name = azurerm_resource_group.rg.name
  scopes              = [azurerm_postgresql_flexible_server.pg.id]
  description         = "Alert when storage usage exceeds threshold"
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"

  criteria {
    metric_namespace = "Microsoft.DBforPostgreSQL/flexibleServers"
    metric_name      = "storage_percent"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = var.storage_alert_threshold
  }

  action {
    action_group_id = var.alert_action_group_id
  }

  tags = var.common_tags
}

resource "azurerm_monitor_metric_alert" "connection_alert" {
  count               = var.enable_monitoring && var.alert_action_group_id != null ? 1 : 0
  name                = "${var.pg_name}-connection-alert"
  resource_group_name = azurerm_resource_group.rg.name
  scopes              = [azurerm_postgresql_flexible_server.pg.id]
  description         = "Alert when active connections exceed threshold"
  severity            = 2
  frequency           = "PT5M"
  window_size         = "PT15M"

  criteria {
    metric_namespace = "Microsoft.DBforPostgreSQL/flexibleServers"
    metric_name      = "active_connections"
    aggregation      = "Average"
    operator         = "GreaterThan"
    threshold        = var.connection_alert_threshold
  }

  action {
    action_group_id = var.alert_action_group_id
  }

  tags = var.common_tags
}
