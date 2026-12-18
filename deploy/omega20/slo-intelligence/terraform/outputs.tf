output "workload_identity_client_id" {
  description = "Client ID to set on the omega20-slo service account annotation."
  value       = azurerm_user_assigned_identity.slo.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.slo.principal_id
}

output "slo_events_subscription" {
  value = azurerm_servicebus_subscription.slo_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
