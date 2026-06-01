azure_region = "ukwest"
environment  = "pilot"

# Global CIDR convention (per region_vnet_octet() in Infrastructure/banks/terraform/scripts/deploy_global.sh):
#   southafricanorth = 10.50.0.0/16
#   uksouth          = 10.51.0.0/16
#   westeurope       = 10.52.0.0/16
#   ukwest           = 10.53.0.0/16
# NOTE: the initial ukwest live apply was inadvertently provisioned on
# 10.51.0.0/16 (duplicate of uksouth). Live resources stay on 10.51 until
# a future greenfield re-apply; this IaC reflects the canonical 10.53
# placement so any fresh apply uses the non-colliding CIDR.
vnet_address_space = ["10.53.0.0/16"]

subnet_prefixes = {
  aks          = ["10.53.0.0/22"]
  pg_delegated = ["10.53.4.0/26"]
  kv_pe        = ["10.53.5.0/28"]
  acr_pe       = ["10.53.5.16/28"]
}

aks = {
  kubernetes_version = "1.34"
  sku_tier           = "Standard"
  # Sponsorship sub ukwest quota state (verified at apply time):
  #   - Total Regional vCPUs: 16/30 used (14 free)
  #   - DSv3 family: 8/10 used (2 free) — consumed by the pre-existing
  #     `akskoreneet-ukwest` production cluster.
  #   - DDSv4 family: 8/10 used (2 free)
  #   - Dv3 family: 0/10 used (10 free)
  # PG occupies the remaining DSv3 headroom (D2s_v3 = 2 vCPU), leaving DSv3
  # full. AKS systempool + banks nodepool both land on Dv3 family with 1×
  # Standard_D4_v3 (4 vCPU) each → 8/10 Dv3, fits cleanly under the 14 vCPU
  # regional cap. Once the Sponsorship regional cap is lifted we can flip the
  # AKS nodepools back to D4s_v3 (DSv3) and scale 2-6 nodes per pool.
  # NOTE: ukwest does not support availability zones at all (Azure API
  # returns supported zones = '' for this region). Both AKS nodepools must
  # omit the `zones` field; passing an empty list disables zonal pinning.
  min_nodes          = 1
  max_nodes          = 1
  vm_size            = "Standard_D4_v3"
  banks_vm_size      = "Standard_D4_v3"
  os_disk_size_gb    = 128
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
  # Sponsorship sub ukwest DSv3 has 2 vCPU free after the pre-existing prod
  # cluster eats 8/10. GP_Standard_D2s_v3 + HA Disabled fits exactly. Flip
  # back to D4s_v3 + ZoneRedundant once the regional vCPU cap is lifted.
  sku_name                      = "GP_Standard_D2s_v3"
  storage_mb                    = 131072
  storage_tier                  = "P15"
  backup_retention_days         = 35
  geo_redundant_backup_enabled  = true
  high_availability_mode        = "Disabled"
  administrator_login           = "korenetadmin"
  public_network_access_enabled = false
  # ukwest is a non-zonal region for this Sponsorship sub; omit zone pinning
  # entirely. Module treats empty string as "unset" (passes null to azurerm).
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
