variable "azure_region" {
  description = "Azure region key (e.g. 'southafricanorth', 'eastus')."
  type        = string
}

variable "environment" {
  description = "Environment name (e.g. 'prod', 'pilot')."
  type        = string
  default     = "prod"
}

variable "resource_group_name" {
  description = "Resource group name. Defaults to rg-korenet-banks-<region>."
  type        = string
  default     = null
}

variable "vnet_address_space" {
  description = "CIDR space for the regional VNet."
  type        = list(string)
}

variable "subnet_prefixes" {
  description = "Per-subnet CIDR blocks within the VNet."
  type = object({
    aks          = list(string)
    pg_delegated = list(string)
    kv_pe        = list(string)
    acr_pe       = list(string)
  })
}

variable "aks" {
  description = "AKS cluster configuration."
  type = object({
    kubernetes_version   = optional(string, "1.34")
    sku_tier             = optional(string, "Standard") # Free, Standard, Premium
    min_nodes            = optional(number, 2)
    max_nodes            = optional(number, 10)
    vm_size              = optional(string, "Standard_D4s_v3")
    # Override the vm_size for the dedicated banks workload nodepool. When
    # null (default) the banks pool inherits var.aks.vm_size. Required for
    # regions where the systempool was created on a VM family whose quota is
    # now exhausted and the banks pool needs to land on a different family
    # (e.g. westeurope: systempool on DSv3 but banks must land on Dv3).
    banks_vm_size        = optional(string, null)
    os_disk_size_gb      = optional(number, 128)
    availability_zones   = optional(list(string), ["1", "2", "3"])
    workload_identity    = optional(bool, true)
    oidc_issuer          = optional(bool, true)
    azure_policy_enabled = optional(bool, true)
    network_plugin       = optional(string, "azure")
    network_policy       = optional(string, "calico")
  })
}

variable "key_vault" {
  description = "Key Vault Premium (HSM-backed) configuration."
  type = object({
    sku                           = optional(string, "premium")
    soft_delete_retention_days    = optional(number, 90)
    purge_protection_enabled      = optional(bool, true)
    public_network_access_enabled = optional(bool, false)
  })
  default = {}
}

variable "postgresql" {
  description = "Azure PostgreSQL Flexible Server configuration."
  type = object({
    version                       = optional(string, "16")
    sku_name                      = optional(string, "GP_Standard_D2s_v3")
    storage_mb                    = optional(number, 65536)
    storage_tier                  = optional(string, "P10")
    backup_retention_days         = optional(number, 35)
    geo_redundant_backup_enabled  = optional(bool, true)
    high_availability_mode        = optional(string, "ZoneRedundant") # Disabled | SameZone | ZoneRedundant
    administrator_login           = optional(string, "korenetadmin")
    public_network_access_enabled = optional(bool, false)
    # Empty string => let Azure pick any available zone. Required workaround for
    # subscriptions (e.g. Sponsorship) where specific zones are unavailable for
    # PG Flexible Server even though they are valid Azure AZs.
    zone                          = optional(string, "1")
    standby_zone                  = optional(string, "2")
  })
  default = {}
}

variable "key_vault_deployer_ip_overrides" {
  description = "Optional explicit list of CIDRs/IPs to whitelist on the regional KV. When empty the module discovers the deployer's egress IP via api.ipify.org."
  type        = list(string)
  default     = []
}

variable "tags" {
  description = "Common tags applied to every resource."
  type        = map(string)
  default = {
    Project   = "KoreNet"
    Component = "BankPlatform"
    ManagedBy = "Terraform"
    Module    = "region-platform"
  }
}

variable "log_analytics_workspace_id" {
  description = "Optional Log Analytics workspace resource id for AKS diagnostics."
  type        = string
  default     = null
}
