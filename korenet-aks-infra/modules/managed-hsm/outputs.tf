output "managed_hsm_id" {
  description = "Managed HSM resource ID"
  value       = azurerm_key_vault_managed_hardware_security_module.main.id
}

output "managed_hsm_url" {
  description = "Managed HSM URL"
  value       = azurerm_key_vault_managed_hardware_security_module.main.hsm_uri
}

output "managed_hsm_name" {
  description = "Managed HSM name"
  value       = azurerm_key_vault_managed_hardware_security_module.main.name
}
