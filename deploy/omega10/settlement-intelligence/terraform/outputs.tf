output "workload_identity_client_id" {
  description = "Client ID to set on the omega10-sie service account annotation."
  value       = azurerm_user_assigned_identity.sie.client_id
}

output "workload_identity_principal_id" {
  description = "Principal (object) ID of the SIE managed identity."
  value       = azurerm_user_assigned_identity.sie.principal_id
}

output "settlement_events_topic" {
  value = azurerm_servicebus_topic.settlement_events.name
}

output "settlement_errors_topic" {
  value = azurerm_servicebus_topic.settlement_errors.name
}

output "aks_oidc_issuer_url" {
  value = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
}
