output "workload_identity_client_id" {
  description = "Client ID to annotate on the omega20-dr service account."
  value       = azurerm_user_assigned_identity.dr.client_id
}

output "workload_identity_principal_id" {
  description = "Principal ID of the DR user-assigned identity."
  value       = azurerm_user_assigned_identity.dr.principal_id
}

output "dr_consumer_subscription" {
  description = "Name of the sentinel-events consumer subscription."
  value       = azurerm_servicebus_subscription.dr_consumer.name
}

output "aks_oidc_issuer_url" {
  description = "OIDC issuer URL of the AKS cluster."
  value       = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
