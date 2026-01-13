output "aks_cluster_name" {
  description = "AKS cluster name"
  value       = module.aks_binding.aks_cluster_name
}

output "aks_resource_group" {
  description = "AKS resource group"
  value       = module.aks_binding.aks_resource_group
}

output "acr_login_server" {
  description = "ACR login server URL"
  value       = module.aks_binding.acr_login_server
}

output "keyvault_uri" {
  description = "Key Vault URI"
  value       = module.aks_binding.keyvault_uri
}

output "appinsights_instrumentation_key" {
  description = "Application Insights instrumentation key"
  value       = module.aks_binding.appinsights_instrumentation_key
  sensitive   = true
}

output "servicebus_namespace" {
  description = "Service Bus namespace"
  value       = module.aks_binding.servicebus_namespace
}

output "cosmos_endpoint" {
  description = "Cosmos DB endpoint"
  value       = module.aks_binding.cosmos_endpoint
}

output "sql_fqdn" {
  description = "SQL Server FQDN"
  value       = module.aks_binding.sql_fqdn
}

output "ingress_controller_ip" {
  description = "Ingress controller external IP"
  value       = module.ingress.ingress_controller_ip
}

output "korenet_api_url" {
  description = "KoreNet API URL"
  value       = "https://api.korenet.cloud"
}

output "fabric_data_url" {
  description = "Fabric Data gRPC URL"
  value       = "https://fabric.korenet.cloud"
}
