module "region_platform" {
  source = "../modules/region-platform"

  azure_region                    = var.azure_region
  environment                     = var.environment
  vnet_address_space              = var.vnet_address_space
  subnet_prefixes                 = var.subnet_prefixes
  aks                             = var.aks
  key_vault                       = var.key_vault
  postgresql                      = var.postgresql
  log_analytics_workspace_id      = var.log_analytics_workspace_id
  tags                            = var.tags
  key_vault_deployer_ip_overrides = var.key_vault_deployer_ip_overrides
}
