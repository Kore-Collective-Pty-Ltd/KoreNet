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
  # Sponsorship-sub quota: standardDSv5Family has 0 vCPU available in westeurope.
  # Standard_D4s_v3 (DSv3 family) is the closest VM size with available quota.
  # 2 nodes x 4 vCPU = 8 vCPU, well within the 82 vCPU regional headroom.
  vm_size            = "Standard_D4s_v3"
  os_disk_size_gb    = 128
  # westeurope only has zone 3 available in this Sponsorship sub for AKS workers.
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
  # westeurope: zones 1 and 2 are not available for PG flexible server in this
  # Sponsorship sub; only zone 3. Single-zone (HA disabled) for the pilot.
  # When the Sponsorship sub later gets multi-AZ capability we can flip back to
  # ZoneRedundant with zone=3, standby_zone=2 (or whichever AZ unlocks first).
  high_availability_mode        = "Disabled"
  administrator_login           = "korenetadmin"
  public_network_access_enabled = false
  zone                          = "3"
  standby_zone                  = "3"
}

tags = {
  Project     = "KoreNet"
  Component   = "BankPlatform"
  Environment = "pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
}
