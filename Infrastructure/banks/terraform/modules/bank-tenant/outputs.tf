output "institution_id" {
  value = var.bank.institution_id
}

output "sql_schema_name" {
  value = var.bank.sql_schema_name
}

output "sql_login_name" {
  value = var.bank.sql_login_name
}

output "kv_key_id" {
  value = azurerm_key_vault_key.bank_signing.id
}

output "kv_key_version" {
  value = azurerm_key_vault_key.bank_signing.version
}

output "namespace_manifest_path" {
  value = local_file.k8s_namespace.filename
}
