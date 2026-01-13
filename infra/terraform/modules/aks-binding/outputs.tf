output "aks_cluster_name" {
  description = "AKS cluster name"
  value       = data.azurerm_kubernetes_cluster.aks.name
}

output "aks_resource_group" {
  description = "AKS resource group"
  value       = data.azurerm_kubernetes_cluster.aks.resource_group_name
}

output "aks_host" {
  description = "AKS API server host"
  value       = data.azurerm_kubernetes_cluster.aks.kube_config[0].host
  sensitive   = true
}

output "aks_client_certificate" {
  description = "AKS client certificate"
  value       = base64decode(data.azurerm_kubernetes_cluster.aks.kube_config[0].client_certificate)
  sensitive   = true
}

output "aks_client_key" {
  description = "AKS client key"
  value       = base64decode(data.azurerm_kubernetes_cluster.aks.kube_config[0].client_key)
  sensitive   = true
}

output "aks_cluster_ca_certificate" {
  description = "AKS cluster CA certificate"
  value       = base64decode(data.azurerm_kubernetes_cluster.aks.kube_config[0].cluster_ca_certificate)
  sensitive   = true
}

output "aks_kubelet_identity_object_id" {
  description = "AKS kubelet identity object ID"
  value       = data.azurerm_kubernetes_cluster.aks.kubelet_identity[0].object_id
}

output "acr_login_server" {
  description = "ACR login server"
  value       = data.azurerm_container_registry.acr.login_server
}

output "keyvault_uri" {
  description = "Key Vault URI"
  value       = data.azurerm_key_vault.config.vault_uri
}

output "appinsights_instrumentation_key" {
  description = "Application Insights instrumentation key"
  value       = data.azurerm_application_insights.appinsights.instrumentation_key
  sensitive   = true
}

output "appinsights_connection_string" {
  description = "Application Insights connection string"
  value       = data.azurerm_application_insights.appinsights.connection_string
  sensitive   = true
}

output "servicebus_namespace" {
  description = "Service Bus namespace"
  value       = data.azurerm_servicebus_namespace.servicebus.name
}

output "servicebus_connection_string" {
  description = "Service Bus connection string"
  value       = data.azurerm_servicebus_namespace.servicebus.default_primary_connection_string
  sensitive   = true
}

output "cosmos_endpoint" {
  description = "Cosmos DB endpoint"
  value       = data.azurerm_cosmosdb_account.cosmos.endpoint
}

output "cosmos_connection_string" {
  description = "Cosmos DB connection string"
  value       = data.azurerm_cosmosdb_account.cosmos.primary_sql_connection_string
  sensitive   = true
}

output "sql_fqdn" {
  description = "SQL Server FQDN"
  value       = data.azurerm_mssql_server.sql.fully_qualified_domain_name
}

output "sql_connection_string" {
  description = "SQL Server connection string template"
  value       = "Server=tcp:${data.azurerm_mssql_server.sql.fully_qualified_domain_name},1433;Database=korenet;Encrypt=True;TrustServerCertificate=False;Connection Timeout=30;"
  sensitive   = true
}
