azure_region = "uksouth"
environment  = "pilot"

vnet_address_space = ["10.51.0.0/16"]

subnet_prefixes = {
  aks          = ["10.51.0.0/22"]
  pg_delegated = ["10.51.4.0/26"]
  kv_pe        = ["10.51.5.0/28"]
  acr_pe       = ["10.51.5.16/28"]
}

aks = {
  kubernetes_version = "1.34"
  sku_tier           = "Standard"
  # Sponsorship sub uksouth has Total Regional vCPUs capped at 10/10. After
  # scaling PG down to GP_Standard_D2s_v3 (2 vCPU, no standby) we have 8 vCPU
  # free; a single Standard_D4s_v3 node (4 vCPU) fits with headroom. Once the
  # Sponsorship regional vCPU cap is lifted we can flip back to min/max 2-6
  # nodes per the standard pilot profile.
  min_nodes          = 1
  max_nodes          = 1
  vm_size            = "Standard_D4s_v3"
  os_disk_size_gb    = 128
  availability_zones = ["1", "2", "3"]
}

key_vault = {
  sku                           = "premium"
  soft_delete_retention_days    = 90
  purge_protection_enabled      = true
  public_network_access_enabled = false
}

postgresql = {
  version                       = "16"
  # Sponsorship sub uksouth Total Regional vCPUs cap (10) forces us to drop
  # PG from GP_Standard_D4s_v3 + ZoneRedundant standby (8 vCPU) down to
  # GP_Standard_D2s_v3 + HA Disabled (2 vCPU) so the AKS cluster has room.
  # Storage and backup posture unchanged. Flip back to D4s_v3 + ZoneRedundant
  # once the regional vCPU cap is lifted.
  sku_name                      = "GP_Standard_D2s_v3"
  storage_mb                    = 131072
  storage_tier                  = "P15"
  backup_retention_days         = 35
  geo_redundant_backup_enabled  = true
  high_availability_mode        = "Disabled"
  administrator_login           = "korenetadmin"
  public_network_access_enabled = false
}

tags = {
  Project     = "KoreNet"
  Component   = "BankPlatform"
  Environment = "pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
}
