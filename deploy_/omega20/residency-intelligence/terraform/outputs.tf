output "workload_identity_client_id" {
  description = "Client ID to set on the omega20-res service account annotation."
  value       = azurerm_user_assigned_identity.res.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.res.principal_id
}

output "res_events_subscription" {
  value = azurerm_servicebus_subscription.res_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
