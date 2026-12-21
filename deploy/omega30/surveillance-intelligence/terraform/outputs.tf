output "workload_identity_client_id" {
  description = "Client ID to set on the omega30-surv service account annotation."
  value       = azurerm_user_assigned_identity.surv.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.surv.principal_id
}

output "surv_events_subscription" {
  value = azurerm_servicebus_subscription.surv_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
