output "institution_id" {
  value = var.bank.institution_id
}

output "sql_database_name" { value = "KoreNetProd" }

output "sql_schema" { value = var.bank.sql_schema }

output "kv_key_id" {
  value = azurerm_key_vault_key.bank_signing.id
}

output "kv_key_version" {
  value = azurerm_key_vault_key.bank_signing.version
}

output "namespace_manifest_path" {
  value = local_file.k8s_namespace.filename
}

output "sql_provisioning_request_path" { value = local_file.sql_provisioning_request.filename }
