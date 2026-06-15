# terraform {
#   backend "azurerm" {
#     resource_group_name  = "tfstate-rg"
#     storage_account_name = "korenetterraform"
#     container_name       = "tfstate"
#     key                  = "korenet-aks.terraform.tfstate"
#     use_azuread_auth     = true
#   }
# }
