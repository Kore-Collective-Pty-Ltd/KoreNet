output "workload_identity_client_id" {
  description = "Client ID to set on the omega40-corridor service account annotation."
  value       = azurerm_user_assigned_identity.corridor.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.corridor.principal_id
}

output "corridor_events_subscription" {
  value = azurerm_servicebus_subscription.corridor_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
