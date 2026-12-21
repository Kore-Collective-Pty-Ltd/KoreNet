output "resource_group_name" {
  value = azurerm_resource_group.essl.name
}

output "aks_cluster_name" {
  value = module.aks.cluster_name
}

output "aks_kube_config" {
  value     = module.aks.kube_config
  sensitive = true
}

output "acr_login_server" {
  value = module.acr.login_server
}

output "key_vault_name" {
  value = module.keyvault.key_vault_name
}

output "key_vault_uri" {
  value = module.keyvault.key_vault_uri
}

output "postgres_fqdn" {
  value = module.postgres.fqdn
}

output "postgres_database" {
  value = module.postgres.database_name
}

output "redis_hostname" {
  value = module.redis.hostname
}

output "redis_port" {
  value = module.redis.port
}

output "storage_account_name" {
  value = module.storage.account_name
}

output "storage_blob_endpoint" {
  value = module.storage.blob_endpoint
}

output "eventhubs_namespace" {
  value = module.eventhubs.namespace_name
}

output "eventhubs_connection_string" {
  value     = module.eventhubs.connection_string
  sensitive = true
}

output "log_analytics_workspace_id" {
  value = module.monitoring.log_analytics_workspace_id
}

output "app_insights_connection_string" {
  value     = module.monitoring.app_insights_connection_string
  sensitive = true
}
