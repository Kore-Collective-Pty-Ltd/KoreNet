output "institution_id" {
  value = var.bank.institution_id
}

output "pg_database_name" {
  value = azurerm_mssql_database.bank.name
}

output "pg_role_name" {
  value = mssql_login.bank.login_name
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
