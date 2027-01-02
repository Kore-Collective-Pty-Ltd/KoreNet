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





output "vnet_id" {
  value = module.region_platform.vnet_id
}



output "sql_server_fqdn" { value = module.region_platform.sql_server_fqdn }
output "sql_database_name" { value = module.region_platform.sql_database_name }
