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
  # Sponsorship sub westeurope rejects ALL three zones (1/2/3) for AKS too;
  # empty list means "no AZ pinning", letting Azure place workers wherever
  # capacity exists in the region.
  availability_zones = []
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
  # Sponsorship sub westeurope rejects zones 1, 2 AND 3 for PG Flexible Server
  # (AvailabilityZoneNotAvailable on each). Setting zone="" tells the module
  # to omit the zone field so Azure picks any available AZ at create time.
  # HA disabled for the pilot; flip back to ZoneRedundant once the sub gets
  # multi-AZ capacity.
  high_availability_mode        = "Disabled"
  administrator_login           = "korenetadmin"
  public_network_access_enabled = false
  zone                          = ""
  standby_zone                  = ""
}

tags = {
  Project     = "KoreNet"
  Component   = "BankPlatform"
  Environment = "pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
}
