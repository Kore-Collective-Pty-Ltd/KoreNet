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
    sql_pe       = list(string)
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

variable "sqlserver" {
  description = "Azure SQL logical server + KoreNetProd database configuration."
  type = object({
    sku_name                      = optional(string, "GP_Gen5_2")
    max_size_gb                   = optional(number, 512)
    collation                     = optional(string, "SQL_Latin1_General_CP1_CI_AS")
    backup_retention_days         = optional(number, 35)
    geo_redundant_backup_enabled  = optional(bool, true)
    zone_redundant                = optional(bool, true)
    administrator_login           = optional(string, "korenetadmin")
    public_network_access_enabled = optional(bool, false)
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
