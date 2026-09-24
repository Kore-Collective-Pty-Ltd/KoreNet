resource "azurerm_postgresql_flexible_server" "main" {
  name                   = var.server_name
  resource_group_name    = var.resource_group_name
  location               = var.location
  version                = "16"
  delegated_subnet_id    = var.subnet_id
  private_dns_zone_id    = var.private_dns_zone_id
  administrator_login    = var.admin_username
  administrator_password = var.admin_password
  storage_mb             = 32768
  sku_name               = "GP_Standard_D2s_v3"
  tags                   = var.tags

  high_availability {
    mode = "ZoneRedundant"
  }

  backup_retention_days = 35
}

resource "azurerm_postgresql_flexible_server_database" "essl" {
  name      = var.database_name
  server_id = azurerm_postgresql_flexible_server.main.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

resource "azurerm_postgresql_flexible_server_configuration" "extensions" {
  server_id = azurerm_postgresql_flexible_server.main.id
  name      = "azure.extensions"
  value     = "UUID-OSSP,PGCRYPTO"
}

variable "server_name" { type = string }
variable "resource_group_name" { type = string }
variable "location" { type = string }
variable "database_name" { type = string }
variable "admin_username" { type = string }
variable "admin_password" { type = string }
variable "subnet_id" { type = string }
variable "private_dns_zone_id" { type = string }
variable "tags" { type = map(string) }

output "fqdn" { value = azurerm_postgresql_flexible_server.main.fqdn }
output "database_name" { value = azurerm_postgresql_flexible_server_database.essl.name }
output "server_id" { value = azurerm_postgresql_flexible_server.main.id }
