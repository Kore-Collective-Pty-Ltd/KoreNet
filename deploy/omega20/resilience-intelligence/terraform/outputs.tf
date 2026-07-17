output "workload_identity_client_id" {
  description = "Client ID to set on the omega20-res2 service account annotation."
  value       = azurerm_user_assigned_identity.res2.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.res2.principal_id
}

output "res2_events_subscription" {
  value = azurerm_servicebus_subscription.res2_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
