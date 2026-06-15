resource "azurerm_storage_account" "main" {
  name                     = var.storage_account_name
  resource_group_name      = var.resource_group_name
  location                 = var.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  min_tls_version          = "TLS1_2"
  tags                     = var.tags

  blob_properties {
    versioning_enabled = true
    delete_retention_policy {
      days = 30
    }
  }
}

resource "azurerm_storage_container" "reports" {
  name                  = "essl-reports"
  storage_account_name  = azurerm_storage_account.main.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "runs" {
  name                  = "essl-runs"
  storage_account_name  = azurerm_storage_account.main.name
  container_access_type = "private"
}

variable "storage_account_name" { type = string }
variable "resource_group_name" { type = string }
variable "location" { type = string }
variable "tags" { type = map(string) }

output "account_name" { value = azurerm_storage_account.main.name }
output "blob_endpoint" { value = azurerm_storage_account.main.primary_blob_endpoint }
output "access_key" {
  value     = azurerm_storage_account.main.primary_access_key
  sensitive = true
}
