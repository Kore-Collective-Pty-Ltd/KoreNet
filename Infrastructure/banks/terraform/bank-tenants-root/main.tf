locals {
  shard_path = "${var.inputs_dir}/banks-by-region/${var.azure_region}/shard-${format("%04d", var.shard_index)}.json"
  banks      = jsondecode(file(local.shard_path))

  mssql_host         = data.terraform_remote_state.region_platform.outputs.mssql_server_fqdn
  mssql_admin_login  = data.terraform_remote_state.region_platform.outputs.mssql_admin_login
  mssql_admin_secret_id = data.terraform_remote_state.region_platform.outputs.mssql_admin_password_secret_id
  mssql_admin_password = data.azurerm_key_vault_secret.mssql_admin.value

  key_vault_id   = data.terraform_remote_state.region_platform.outputs.key_vault_id
  key_vault_name = data.terraform_remote_state.region_platform.outputs.key_vault_name
}

# ---------------------------------------------------------------------------
# Read the regional platform's outputs (SQL endpoint, KV id) from its state.
# ---------------------------------------------------------------------------

data "terraform_remote_state" "region_platform" {
  backend = "azurerm"

  config = {
    resource_group_name  = var.region_platform_state_resource_group
    storage_account_name = var.region_platform_state_storage_account
    container_name       = var.region_platform_state_container
    key                  = "${var.azure_region}.tfstate"
  }
}

# Look up the PG admin password from the regional Key Vault. The Terraform
# identity must hold Key Vault Secrets User on the regional KV (granted as
# part of the region-platform's bootstrap role assignments).
data "azurerm_key_vault" "regional" {
  name                = local.key_vault_name
  resource_group_name = data.terraform_remote_state.region_platform.outputs.resource_group_name
}

data "azurerm_key_vault_secret" "mssql_admin" {
  name         = "psql-korenet-banks-${var.azure_region}-admin-password"
  key_vault_id = data.azurerm_key_vault.regional.id
}

# ---------------------------------------------------------------------------
# Fan out: instantiate the bank-tenant module once per bank in this shard.
# ---------------------------------------------------------------------------

module "bank" {
  source   = "../modules/bank-tenant"
  for_each = local.banks

  bank                = each.value
  mssql_server_id     = data.terraform_remote_state.region_platform.outputs.mssql_server_id
  key_vault_id        = local.key_vault_id
  manifest_output_dir = var.manifest_output_dir
  tags                = var.tags
}
