output "workload_identity_client_id" {
  description = "Client ID to set on the omega30-setrisk service account annotation."
  value       = azurerm_user_assigned_identity.setrisk.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.setrisk.principal_id
}

output "setrisk_events_subscription" {
  value = azurerm_servicebus_subscription.setrisk_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
