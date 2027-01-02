locals {
  shard_path = "${var.inputs_dir}/banks-by-region/${var.azure_region}/shard-${format("%04d", var.shard_index)}.json"
  banks      = jsondecode(file(local.shard_path))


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

# Regional Key Vault binding; no database administrator password is read.
data "azurerm_key_vault" "regional" {
  name                = local.key_vault_name
  resource_group_name = data.terraform_remote_state.region_platform.outputs.resource_group_name
}



# ---------------------------------------------------------------------------
# Fan out: instantiate the bank-tenant module once per bank in this shard.
# ---------------------------------------------------------------------------

module "bank" {
  source   = "../modules/bank-tenant"
  for_each = local.banks

  bank                = each.value
  key_vault_id        = local.key_vault_id
  sql_server_fqdn     = data.terraform_remote_state.region_platform.outputs.sql_server_fqdn
  manifest_output_dir = var.manifest_output_dir
  tags                = var.tags
}
