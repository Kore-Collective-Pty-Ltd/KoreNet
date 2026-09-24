resource "azurerm_key_vault_managed_hardware_security_module" "main" {
  name                       = "mhsm-${var.environment}"
  resource_group_name        = var.resource_group_name
  location                   = var.location
  sku_name                   = "Standard_B1"
  tenant_id                  = var.tenant_id
  admin_object_ids           = ["555cfef1-9469-4c5a-87b2-d50fa89f876a"]
  purge_protection_enabled   = true
  soft_delete_retention_days = 90

  tags = {
    environment = var.environment
  }
}

resource "null_resource" "hsm_activation_note" {
  provisioner "local-exec" {
    command = <<EOT
      echo "Managed HSM created but requires activation via:"
      echo "az keyvault security-domain download --hsm-name ${azurerm_key_vault_managed_hardware_security_module.main.name} --security-domain-type Standard --quorum 2 --output-file security_domain.json"
      echo "See: https://learn.microsoft.com/en-us/azure/key-vault/managed-hsm/quick-create-cli"
    EOT
  }

  depends_on = [azurerm_key_vault_managed_hardware_security_module.main]
}
