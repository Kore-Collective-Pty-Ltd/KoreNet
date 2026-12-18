output "workload_identity_client_id" {
  description = "Client ID to set on the omega10-shi service account annotation."
  value       = azurerm_user_assigned_identity.shi.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.shi.principal_id
}

output "infrastructure_errors_topic" {
  value = azurerm_servicebus_topic.infra_errors.name
}

output "shi_events_subscription" {
  value = azurerm_servicebus_subscription.shi_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
