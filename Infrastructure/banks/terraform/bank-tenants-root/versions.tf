terraform {
  required_version = ">= 1.6.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.110"
    }
    postgresql = {
      source  = "cyrilgdn/postgresql"
      version = "~> 1.22"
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

# PostgreSQL provider — points at the regional flexible server. The connection
# is brokered through the AKS cluster's private link, so this root must run
# from a host that can reach the private endpoint (jumpbox / pipeline agent in
# the same VNet, or via Azure Bastion).
provider "postgresql" {
  host            = local.pg_host
  port            = 5432
  username        = local.pg_admin_login
  password        = local.pg_admin_password
  superuser       = false
  sslmode         = "require"
  connect_timeout = 30
  database        = "postgres"
}
