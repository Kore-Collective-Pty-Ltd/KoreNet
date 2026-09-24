output "workload_identity_client_id" {
  description = "Client ID to set on the omega20-tei service account annotation."
  value       = azurerm_user_assigned_identity.tei.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.tei.principal_id
}

output "tei_events_subscription" {
  value = azurerm_servicebus_subscription.tei_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
