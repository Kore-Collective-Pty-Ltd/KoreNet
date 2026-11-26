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

output "postgresql_server_id" {
  value = azurerm_postgresql_flexible_server.this.id
}

output "postgresql_server_name" {
  value = azurerm_postgresql_flexible_server.this.name
}

output "postgresql_server_fqdn" {
  value = azurerm_postgresql_flexible_server.this.fqdn
}

output "postgresql_admin_login" {
  value = azurerm_postgresql_flexible_server.this.administrator_login
}

output "postgresql_admin_password_secret_id" {
  value     = azurerm_key_vault_secret.pg_admin_password.id
  sensitive = true
}

output "tags" {
  value = local.tags
}
