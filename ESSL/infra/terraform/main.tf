terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.100"
    }
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 2.47"
    }
  }

  backend "azurerm" {
    resource_group_name  = "korenetprod"
    storage_account_name = "korenettfstate"
    container_name       = "essl-tfstate"
    key                  = "essl.terraform.tfstate"
  }
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy = false
    }
  }
}

data "azurerm_client_config" "current" {}

resource "azurerm_resource_group" "essl" {
  name     = var.resource_group_name
  location = var.location
  tags     = var.tags
}

module "networking" {
  source              = "./modules/networking"
  resource_group_name = azurerm_resource_group.essl.name
  location            = azurerm_resource_group.essl.location
  vnet_name           = "${var.prefix}-vnet"
  vnet_address_space  = var.vnet_address_space
  tags                = var.tags
}

module "aks" {
  source              = "./modules/aks"
  resource_group_name = azurerm_resource_group.essl.name
  location            = azurerm_resource_group.essl.location
  cluster_name        = var.aks_cluster_name
  dns_prefix          = var.prefix
  kubernetes_version  = var.kubernetes_version
  node_count          = var.aks_node_count
  node_vm_size        = var.aks_node_vm_size
  vnet_subnet_id      = module.networking.aks_subnet_id
  acr_id              = module.acr.acr_id
  log_analytics_id    = module.monitoring.log_analytics_id
  tags                = var.tags
}

module "acr" {
  source              = "./modules/acr"
  resource_group_name = azurerm_resource_group.essl.name
  location            = azurerm_resource_group.essl.location
  acr_name            = var.acr_name
  tags                = var.tags
}

module "keyvault" {
  source              = "./modules/keyvault"
  resource_group_name = azurerm_resource_group.essl.name
  location            = azurerm_resource_group.essl.location
  key_vault_name      = "${var.prefix}-kv"
  tenant_id           = data.azurerm_client_config.current.tenant_id
  aks_identity_id     = module.aks.kubelet_identity_object_id
  tags                = var.tags
}

module "postgres" {
  source              = "./modules/postgres"
  resource_group_name = azurerm_resource_group.essl.name
  location            = azurerm_resource_group.essl.location
  server_name         = "${var.prefix}-pg"
  database_name       = "essl"
  admin_username      = var.pg_admin_username
  admin_password      = var.pg_admin_password
  subnet_id           = module.networking.db_subnet_id
  private_dns_zone_id = module.networking.postgres_private_dns_zone_id
  tags                = var.tags
}

module "redis" {
  source              = "./modules/redis"
  resource_group_name = azurerm_resource_group.essl.name
  location            = azurerm_resource_group.essl.location
  redis_name          = "${var.prefix}-redis"
  subnet_id           = module.networking.db_subnet_id
  tags                = var.tags
}

module "storage" {
  source               = "./modules/storage"
  resource_group_name  = azurerm_resource_group.essl.name
  location             = azurerm_resource_group.essl.location
  storage_account_name = "${var.prefix}storage"
  tags                 = var.tags
}

module "eventhubs" {
  source              = "./modules/eventhubs"
  resource_group_name = azurerm_resource_group.essl.name
  location            = azurerm_resource_group.essl.location
  namespace_name      = "${var.prefix}-ehns"
  tags                = var.tags
}

module "monitoring" {
  source              = "./modules/monitoring"
  resource_group_name = azurerm_resource_group.essl.name
  location            = azurerm_resource_group.essl.location
  prefix              = var.prefix
  tags                = var.tags
}
