variable "subscription_id" {
  description = "Target Azure subscription id (Microsoft Azure Sponsorship)."
  type        = string
  default     = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
}

variable "azure_region" {
  description = "Azure region to deploy the platform into."
  type        = string
}

variable "environment" {
  description = "Environment name."
  type        = string
  default     = "prod"
}

variable "vnet_address_space" {
  description = "Regional VNet CIDR."
  type        = list(string)
}

variable "subnet_prefixes" {
  description = "Regional subnet CIDRs."
  type = object({
    aks          = list(string)
    pg_delegated = list(string)
    kv_pe        = list(string)
    acr_pe       = list(string)
  })
}

variable "aks" {
  description = "AKS configuration."
  type = object({
    kubernetes_version   = optional(string, "1.34")
    sku_tier             = optional(string, "Standard")
    min_nodes            = optional(number, 2)
    max_nodes            = optional(number, 10)
    vm_size              = optional(string, "Standard_D4s_v3")
    banks_vm_size        = optional(string, null)
    os_disk_size_gb      = optional(number, 128)
    availability_zones   = optional(list(string), ["1", "2", "3"])
    workload_identity    = optional(bool, true)
    oidc_issuer          = optional(bool, true)
    azure_policy_enabled = optional(bool, true)
    network_plugin       = optional(string, "azure")
    network_policy       = optional(string, "calico")
  })
  default = {}
}

variable "key_vault" {
  description = "Key Vault configuration."
  type = object({
    sku                           = optional(string, "premium")
    soft_delete_retention_days    = optional(number, 90)
    purge_protection_enabled      = optional(bool, true)
    public_network_access_enabled = optional(bool, false)
  })
  default = {}
}

variable "postgresql" {
  description = "PostgreSQL flexible server configuration."
  type = object({
    version                       = optional(string, "16")
    sku_name                      = optional(string, "GP_Standard_D2s_v3")
    storage_mb                    = optional(number, 65536)
    storage_tier                  = optional(string, "P10")
    backup_retention_days         = optional(number, 35)
    geo_redundant_backup_enabled  = optional(bool, true)
    high_availability_mode        = optional(string, "ZoneRedundant")
    administrator_login           = optional(string, "korenetadmin")
    public_network_access_enabled = optional(bool, false)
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

variable "log_analytics_workspace_id" {
  description = "Optional Log Analytics workspace id for AKS diagnostics."
  type        = string
  default     = null
}

variable "tags" {
  description = "Common tags."
  type        = map(string)
  default = {
    Project   = "KoreNet"
    Component = "BankPlatform"
    ManagedBy = "Terraform"
  }
}
