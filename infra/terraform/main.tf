terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.85"
    }
    kubernetes = {
      source  = "hashicorp/kubernetes"
      version = "~> 2.25"
    }
    helm = {
      source  = "hashicorp/helm"
      version = "~> 2.12"
    }
  }

  backend "azurerm" {
    resource_group_name  = "korenetprod"
    storage_account_name = "korenetstate"
    container_name       = "tfstate"
    key                  = "korenet-aks-deployment.tfstate"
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

module "aks_binding" {
  source = "./modules/aks-binding"

  resource_group_name = var.resource_group_name
  location            = var.location
  aks_cluster_name    = var.aks_cluster_name
  acr_name            = var.acr_name
  keyvault_name       = var.keyvault_name
}

module "helm_deploy" {
  source = "./modules/helm-deploy"

  # Note: depends_on removed due to legacy module provider configurations
  # Implicit dependency through variable references handles ordering

  aks_host                   = module.aks_binding.aks_host
  aks_client_certificate     = module.aks_binding.aks_client_certificate
  aks_client_key             = module.aks_binding.aks_client_key
  aks_cluster_ca_certificate = module.aks_binding.aks_cluster_ca_certificate
  acr_login_server           = module.aks_binding.acr_login_server
  keyvault_uri               = module.aks_binding.keyvault_uri
  tenant_id                  = data.azurerm_client_config.current.tenant_id
}

module "keyvault_csi" {
  source = "./modules/keyvault-csi"

  # Note: depends_on removed due to legacy module provider configurations

  aks_host                   = module.aks_binding.aks_host
  aks_client_certificate     = module.aks_binding.aks_client_certificate
  aks_client_key             = module.aks_binding.aks_client_key
  aks_cluster_ca_certificate = module.aks_binding.aks_cluster_ca_certificate
  keyvault_name              = var.keyvault_name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  aks_kubelet_identity       = module.aks_binding.aks_kubelet_identity_object_id
}

module "mtls" {
  source = "./modules/mtls"

  # Note: depends_on removed due to legacy module provider configurations

  aks_host                   = module.aks_binding.aks_host
  aks_client_certificate     = module.aks_binding.aks_client_certificate
  aks_client_key             = module.aks_binding.aks_client_key
  aks_cluster_ca_certificate = module.aks_binding.aks_cluster_ca_certificate
  keyvault_uri               = module.aks_binding.keyvault_uri
}

module "ingress" {
  source = "./modules/ingress"

  # Note: depends_on removed due to legacy module provider configurations

  aks_host                   = module.aks_binding.aks_host
  aks_client_certificate     = module.aks_binding.aks_client_certificate
  aks_client_key             = module.aks_binding.aks_client_key
  aks_cluster_ca_certificate = module.aks_binding.aks_cluster_ca_certificate
  keyvault_name              = var.keyvault_name
  tenant_id                  = data.azurerm_client_config.current.tenant_id
  tls_secret_name            = var.tls_secret_name
}
