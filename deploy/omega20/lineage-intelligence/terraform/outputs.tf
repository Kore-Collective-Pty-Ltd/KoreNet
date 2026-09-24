output "workload_identity_client_id" {
  description = "Client ID to annotate on the omega20-lin service account."
  value       = azurerm_user_assigned_identity.lin.client_id
}

output "workload_identity_principal_id" {
  description = "Principal ID of the LIN user-assigned identity."
  value       = azurerm_user_assigned_identity.lin.principal_id
}

output "lin_consumer_subscription" {
  description = "Name of the sentinel-events consumer subscription."
  value       = azurerm_servicebus_subscription.lin_consumer.name
}

output "aks_oidc_issuer_url" {
  description = "OIDC issuer URL of the AKS cluster."
  value       = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
