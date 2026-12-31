terraform {
  required_version = ">= 1.6.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.110"
    }
    mssql = {
      source  = "PGurnig/mssql"
      version = "~> 0.7"
    }
    random = {
      source  = "hashicorp/random"
      version = "~> 3.6"
    }
    local = {
      source  = "hashicorp/local"
      version = "~> 2.5"
    }
  }

  backend "azurerm" {
    resource_group_name  = "korenet-terraform-state"
    storage_account_name = "korenettfstate"
    container_name       = "banks-tenants"
    # key passed via -backend-config="key=<region>/shard-NNNN.tfstate"
  }
}

provider "azurerm" {
  features {
    key_vault {
      purge_soft_delete_on_destroy    = false
      recover_soft_deleted_key_vaults = true
    }
  }
  subscription_id = var.subscription_id
}

# MSSQL provider — points at the regional Azure SQL server. The connection
# is brokered through the AKS cluster's private endpoint, so this root must run
# from a host that can reach the private endpoint (jumpbox / pipeline agent in
# the same VNet, or via Azure Bastion).
provider "mssql" {
  hostname = local.mssql_host
  port     = 1433
  sql_auth = {
    username = local.mssql_admin_login
    password = local.mssql_admin_password
  }
}

