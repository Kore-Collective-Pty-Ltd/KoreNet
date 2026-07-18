output "workload_identity_client_id" {
  description = "Client ID to set on the omega20-cap service account annotation."
  value       = azurerm_user_assigned_identity.cap.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.cap.principal_id
}

output "cap_events_subscription" {
  value = azurerm_servicebus_subscription.cap_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
