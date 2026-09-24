output "workload_identity_client_id" {
  description = "Client ID to set on the omega10-acm service account annotation."
  value       = azurerm_user_assigned_identity.acm.client_id
}

output "workload_identity_principal_id" {
  value = azurerm_user_assigned_identity.acm.principal_id
}

output "compliance_errors_topic" {
  value = azurerm_servicebus_topic.compliance_errors.name
}

output "acm_events_subscription" {
  value = azurerm_servicebus_subscription.acm_events.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
