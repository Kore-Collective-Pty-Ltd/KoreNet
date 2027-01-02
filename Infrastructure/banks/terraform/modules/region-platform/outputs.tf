output "resource_group_name" {
  value = azurerm_resource_group.this.name
}

output "vnet_id" {
  value = azurerm_virtual_network.this.id
}

output "vnet_name" {
  value = azurerm_virtual_network.this.name
}

output "subnet_ids" {
  value = {
    aks          = azurerm_subnet.aks.id
    pg_delegated = azurerm_subnet.pg.id
    kv_pe        = azurerm_subnet.kv_pe.id
    acr_pe       = azurerm_subnet.acr_pe.id
  }
}

output "aks_cluster_id" {
  value = azurerm_kubernetes_cluster.this.id
}

output "aks_cluster_name" {
  value = azurerm_kubernetes_cluster.this.name
}

output "aks_oidc_issuer_url" {
  value = azurerm_kubernetes_cluster.this.oidc_issuer_url
}

output "key_vault_id" {
  value = azurerm_key_vault.this.id
}

output "key_vault_name" {
  value = azurerm_key_vault.this.name
}

output "key_vault_uri" {
  value = azurerm_key_vault.this.vault_uri
}

output "sql_server_id" { value = data.azurerm_mssql_server.sql.id }
output "sql_server_name" { value = data.azurerm_mssql_server.sql.name }
output "sql_server_fqdn" { value = data.azurerm_mssql_server.sql.fully_qualified_domain_name }
output "sql_database_name" { value = "KoreNetProd" }
output "tags" { value = local.tags }
