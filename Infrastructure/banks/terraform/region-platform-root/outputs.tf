output "resource_group_name" {
  value = module.region_platform.resource_group_name
}

output "aks_cluster_name" {
  value = module.region_platform.aks_cluster_name
}

output "aks_oidc_issuer_url" {
  value = module.region_platform.aks_oidc_issuer_url
}

output "key_vault_id" {
  value = module.region_platform.key_vault_id
}

output "key_vault_name" {
  value = module.region_platform.key_vault_name
}

output "key_vault_uri" {
  value = module.region_platform.key_vault_uri
}

output "postgresql_server_fqdn" {
  value = module.region_platform.postgresql_server_fqdn
}

output "postgresql_admin_login" {
  value = module.region_platform.postgresql_admin_login
}

output "vnet_id" {
  value = module.region_platform.vnet_id
}

output "postgresql_admin_password_secret_id" {
  value     = module.region_platform.postgresql_admin_password_secret_id
  sensitive = true
}
