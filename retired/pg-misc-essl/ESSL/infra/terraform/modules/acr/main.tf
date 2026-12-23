resource "azurerm_container_registry" "main" {
  name                = var.acr_name
  resource_group_name = var.resource_group_name
  location            = var.location
  sku                 = "Premium"
  admin_enabled       = false
  tags                = var.tags

  retention_policy {
    days    = 30
    enabled = true
  }

  georeplications {
    location = "eastus"
  }
}

variable "acr_name" { type = string }
variable "resource_group_name" { type = string }
variable "location" { type = string }
variable "tags" { type = map(string) }

output "acr_id" { value = azurerm_container_registry.main.id }
output "login_server" { value = azurerm_container_registry.main.login_server }
