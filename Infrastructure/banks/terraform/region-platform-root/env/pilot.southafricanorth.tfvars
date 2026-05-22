azure_region = "southafricanorth"
environment  = "pilot"

vnet_address_space = ["10.50.0.0/16"]

subnet_prefixes = {
  aks          = ["10.50.0.0/22"] # 1024 IPs for nodes/pods
  pg_delegated = ["10.50.4.0/26"] # /26 minimum for PG Flexible
  kv_pe        = ["10.50.5.0/28"]
  acr_pe       = ["10.50.5.16/28"]
}

aks = {
  kubernetes_version = "1.34"
  sku_tier           = "Standard"
  min_nodes          = 2
  max_nodes          = 6
  vm_size            = "Standard_D4s_v5"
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
  sku_name                      = "GP_Standard_D2s_v3"
  storage_mb                    = 65536
  storage_tier                  = "P10"
  backup_retention_days         = 35
  geo_redundant_backup_enabled  = true
  high_availability_mode        = "ZoneRedundant"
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
