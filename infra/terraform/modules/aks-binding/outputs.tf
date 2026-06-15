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

# Note: App Insights, Service Bus, Cosmos, SQL outputs removed - use Azure managed services directly via Key Vault secrets
