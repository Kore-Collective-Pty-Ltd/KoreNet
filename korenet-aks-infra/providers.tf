provider "azurerm" {
  subscription_id = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
  
  features {
    key_vault {
      purge_soft_delete_on_destroy = true
    }
    resource_group {
      prevent_deletion_if_contains_resources = false
    }
  }
}

provider "azuread" {
}

data "azurerm_client_config" "current" {}
