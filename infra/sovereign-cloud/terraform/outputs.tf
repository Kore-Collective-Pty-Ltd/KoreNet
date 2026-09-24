output "acr_login_server" {
  value = azurerm_container_registry.acr.login_server
}

output "key_vault_uri" {
  value = azurerm_key_vault.kv.vault_uri
}

output "service_bus_fqdn" {
  value = "${azurerm_servicebus_namespace.sb.name}.servicebus.windows.net"
}

output "event_grid_endpoint" {
  value = azurerm_eventgrid_topic.eg.endpoint
}

output "postgres_fqdn" {
  value = azurerm_postgresql_flexible_server.pg.fqdn
}

output "openai_endpoint" {
  value = azurerm_cognitive_account.openai.endpoint
}

output "aks_oidc_issuer_url" {
  value = azurerm_kubernetes_cluster.aks.oidc_issuer_url
}

output "app_insights_connection_string" {
  value     = azurerm_application_insights.appi.connection_string
  sensitive = true
}
