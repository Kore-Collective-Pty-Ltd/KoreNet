azure_region = "westeurope"
environment  = "pilot"

vnet_address_space = ["10.52.0.0/16"]

subnet_prefixes = {
  aks          = ["10.52.0.0/22"]
  pg_delegated = ["10.52.4.0/26"]
  kv_pe        = ["10.52.5.0/28"]
  acr_pe       = ["10.52.5.16/28"]
}

aks = {
  kubernetes_version = "1.34"
  sku_tier           = "Standard"
  min_nodes          = 2
  max_nodes          = 6
  # westeurope on this Sponsorship sub: DSv5/Dv5 = 0 quota, DSv3 = 8/10 used
  # (existing systempool already consumes the entire DSv3 cap). Dv3 family
  # has 8/20 used (pre-existing prod akskoreneet-westeurope nodepool1 eats
  # 8 vCPU) leaving 12 vCPU free, comfortably fitting 2 x D4_v3 banks pool.
  # systempool was created on Standard_D4s_v3 (DSv3) and cannot be rotated
  # in-place without temporary_name_for_rotation (and not enough headroom
  # to double up during rotation), so we keep it on DSv3 and split out a
  # separate banks_vm_size override on Dv3 for the banks workload pool.
  vm_size            = "Standard_D4s_v3"
  banks_vm_size      = "Standard_D4_v3"
  os_disk_size_gb    = 128
  # Sponsorship sub westeurope initially rejected zones 1/2 for AKS at create
  # time; Azure placed the systempool in zone 3 on its own retry. State now
  # has zones=["3"] and Terraform requires availability_zones to match (any
  # change requires temporary_name_for_rotation which we can't afford on the
  # 8/10 DSv3 cap). Pin to zone 3 to keep state aligned.
  availability_zones = ["3"]
}

key_vault = {
  sku                           = "premium"
  soft_delete_retention_days    = 90
  purge_protection_enabled      = true
  public_network_access_enabled = false
}

postgresql = {
  version                       = "16"
  sku_name                      = "GP_Standard_D2s_v3"
  storage_mb                    = 65536
  storage_tier                  = "P10"
  backup_retention_days         = 35
  geo_redundant_backup_enabled  = true
  # Sponsorship sub westeurope initially rejected zones 1/2/3 for PG Flex on
  # explicit pinning; auto-place succeeded in zone 1. Pin to zone 1 to match
  # state (the only way to change zone is via standby_availability_zone
  # exchange, which requires HA enabled — we keep HA disabled for the pilot).
  # Flip back to ZoneRedundant once the sub gets multi-AZ capacity.
  high_availability_mode        = "Disabled"
  administrator_login           = "korenetadmin"
  public_network_access_enabled = false
  zone                          = "1"
  standby_zone                  = ""
}

tags = {
  Project     = "KoreNet"
  Component   = "BankPlatform"
  Environment = "pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
}
