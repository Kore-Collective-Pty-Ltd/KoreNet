azure_region = "southafricanorth"
environment  = "pilot"

vnet_address_space = ["10.50.0.0/16"]

subnet_prefixes = {
  aks          = ["10.50.0.0/22"] # 1024 IPs for nodes/pods
  kv_pe        = ["10.50.5.0/28"]
  acr_pe       = ["10.50.5.16/28"]
}

aks = {
  kubernetes_version = "1.34"
  sku_tier           = "Standard"
  min_nodes          = 2
  max_nodes          = 6
  # Sponsorship-sub quota: standardDSv5Family has 0 vCPU available in southafricanorth.
  # Standard_D4s_v3 (DSv3 family) has free quota (22 vCPU at last check) and is
  # the closest VM size with available quota. 2 nodes x 4 vCPU = 8 vCPU.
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

tags = {
  Project     = "KoreNet"
  Component   = "BankPlatform"
  Environment = "pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
}
