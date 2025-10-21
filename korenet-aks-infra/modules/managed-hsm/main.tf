resource "azurerm_key_vault_managed_hardware_security_module" "main" {
  name                = "mhsm-${var.environment}"
  resource_group_name = var.resource_group_name
  location            = var.location
  sku_name            = "Standard_B1"
  tenant_id           = var.tenant_id
  purge_protection_enabled = true
  soft_delete_retention_days = 90

  network_acls {
    default_action = "Deny"
    bypass         = "AzureServices"
    ip_rules       = [] # Add specific IPs if needed
    virtual_network_subnet_ids = [var.hsm_subnet_id]
  }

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
