# Outputs for Azure PostgreSQL Flexible Server Module

output "server_id" {
  description = "The ID of the PostgreSQL Flexible Server"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.id
}

output "server_name" {
  description = "The name of the PostgreSQL Flexible Server"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.name
}

output "server_fqdn" {
  description = "The fully qualified domain name of the PostgreSQL server"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.fqdn
}

output "database_name" {
  description = "The name of the database"
  value       = azurerm_postgresql_flexible_server_database.korenet_fabric_db.name
}

output "administrator_login" {
  description = "The administrator login for the PostgreSQL server"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.administrator_login
}

output "connection_string" {
  description = "Connection string template (password not included)"
  value       = "Host=${azurerm_postgresql_flexible_server.korenet_fabric.fqdn};Database=${azurerm_postgresql_flexible_server_database.korenet_fabric_db.name};Username=${azurerm_postgresql_flexible_server.korenet_fabric.administrator_login};SSL Mode=Require"
  sensitive   = false
}

output "ef_core_connection_string" {
  description = "Entity Framework Core connection string template"
  value       = "Host=${azurerm_postgresql_flexible_server.korenet_fabric.fqdn};Database=${azurerm_postgresql_flexible_server_database.korenet_fabric_db.name};Username=${azurerm_postgresql_flexible_server.korenet_fabric.administrator_login};Password=<PASSWORD>;SSL Mode=Require;Trust Server Certificate=false;Pooling=true;Minimum Pool Size=5;Maximum Pool Size=100"
  sensitive   = false
}

output "server_version" {
  description = "The PostgreSQL version"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.version
}

output "sku_name" {
  description = "The SKU name of the server"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.sku_name
}

output "storage_mb" {
  description = "The storage size in MB"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.storage_mb
}

output "high_availability_mode" {
  description = "The high availability mode"
  value       = try(azurerm_postgresql_flexible_server.korenet_fabric.high_availability[0].mode, "Disabled")
}

output "backup_retention_days" {
  description = "Backup retention period in days"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.backup_retention_days
}

output "geo_redundant_backup_enabled" {
  description = "Whether geo-redundant backup is enabled"
  value       = azurerm_postgresql_flexible_server.korenet_fabric.geo_redundant_backup_enabled
}
