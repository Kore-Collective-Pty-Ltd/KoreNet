variable "subscription_id" {
  description = "Azure subscription containing the SA bank AKS cluster."
  type        = string
  nullable    = false
}

variable "tenant_id" {
  description = "Microsoft Entra tenant used by AKS Workload Identity and PostgreSQL authentication."
  type        = string
  nullable    = false
}

variable "resource_group_name" {
  description = "Existing resource group containing the shared SA bank AKS cluster."
  type        = string
  default     = "rg-korenet-banks-southafricanorth"
}

variable "aks_cluster_name" {
  description = "Existing shared SA bank AKS cluster."
  type        = string
  default     = "aks-korenet-banks-southafricanorth"
}

variable "runbook_executor_principal_id" {
  description = "Object ID of the runbook-executor Workload Identity receiving user-credential and namespace-scoped AKS permissions."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[0-9a-fA-F-]{36}$", var.runbook_executor_principal_id))
    error_message = "runbook_executor_principal_id must be a GUID."
  }
}

variable "public_dns_resource_group_name" {
  description = "Existing resource group containing the authoritative public DNS zone."
  type        = string
  default     = "korenetprod"
}

variable "public_dns_zone_name" {
  description = "Authoritative public DNS zone for the seven bank gateway A records."
  type        = string
  default     = "korenet.cloud"

  validation {
    condition     = var.public_dns_zone_name == "korenet.cloud"
    error_message = "public_dns_zone_name must be the authoritative korenet.cloud zone."
  }
}

variable "container_registry_name" {
  description = "Existing ACR used for governed observer, bank MCP, and gateway builds."
  type        = string
  default     = "korenetsacr"

  validation {
    condition     = var.container_registry_name == "korenetsacr"
    error_message = "container_registry_name must be korenetsacr."
  }
}

variable "container_registry_resource_group_name" {
  description = "Existing resource group containing the governed ACR."
  type        = string
  default     = "KoreNet"
}

variable "aks_vnet_id" {
  description = "Resource ID of the existing VNet used by the shared SA bank AKS cluster."
  type        = string
  nullable    = false

  validation {
    condition = can(regex(
      "^/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[^/]+/providers/Microsoft.Network/virtualNetworks/[^/]+$",
      var.aks_vnet_id
    ))
    error_message = "aks_vnet_id must be a complete Azure virtual network resource ID."
  }
}

variable "executor_vnet_id" {
  description = "Resource ID of the existing VNet used by the primary runbook-executor AKS cluster."
  type        = string
  nullable    = false

  validation {
    condition = can(regex(
      "^/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[^/]+/providers/Microsoft.Network/virtualNetworks/[^/]+$",
      var.executor_vnet_id
    ))
    error_message = "executor_vnet_id must be a complete Azure virtual network resource ID."
  }
}

variable "postgres_server_name" {
  description = "Globally unique Azure PostgreSQL Flexible Server name."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.postgres_server_name))
    error_message = "postgres_server_name must be a valid 3-63 character Azure PostgreSQL server name."
  }
}

variable "postgres_admin_object_id" {
  description = "Object ID of the approved Entra user, group, or service principal that bootstraps database roles."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[0-9a-fA-F-]{36}$", var.postgres_admin_object_id))
    error_message = "postgres_admin_object_id must be a GUID."
  }
}

variable "postgres_admin_principal_name" {
  description = "Display name of the approved Entra PostgreSQL administrator."
  type        = string
  nullable    = false
}

variable "postgres_admin_principal_type" {
  description = "Entra principal type used for the PostgreSQL administrator."
  type        = string
  nullable    = false

  validation {
    condition     = contains(["Group", "ServicePrincipal", "User"], var.postgres_admin_principal_type)
    error_message = "postgres_admin_principal_type must be Group, ServicePrincipal, or User."
  }
}

variable "postgres_private_dns_zone_name" {
  description = "Private DNS zone for the SA observer PostgreSQL server."
  type        = string
  default     = "edge-sa.postgres.database.azure.com"

  validation {
    condition     = endswith(var.postgres_private_dns_zone_name, ".postgres.database.azure.com")
    error_message = "The private DNS zone must end with .postgres.database.azure.com."
  }
}

variable "postgres_vnet_cidr" {
  description = "Non-overlapping address space for the PostgreSQL delegated VNet."
  type        = string
  default     = "10.242.0.0/24"
}

variable "postgres_subnet_cidr" {
  description = "Delegated PostgreSQL Flexible Server subnet within postgres_vnet_cidr."
  type        = string
  default     = "10.242.0.0/26"
}

variable "postgres_version" {
  description = "Supported Azure PostgreSQL major version."
  type        = string
  default     = "16"

  validation {
    condition     = contains(["16", "17", "18"], var.postgres_version)
    error_message = "postgres_version must be 16, 17, or 18."
  }
}

variable "postgres_sku_name" {
  description = "Production PostgreSQL Flexible Server SKU."
  type        = string
  default     = "GP_Standard_D2s_v3"
}

variable "postgres_storage_mb" {
  description = "PostgreSQL storage allocation in MiB."
  type        = number
  default     = 131072
}

variable "postgres_storage_tier" {
  description = "PostgreSQL managed disk performance tier."
  type        = string
  default     = "P10"
}

variable "high_availability_mode" {
  description = "Set to ZoneRedundant or SameZone; null disables HA only for non-production validation."
  type        = string
  default     = "ZoneRedundant"
  nullable    = true

  validation {
    condition     = var.high_availability_mode == null || contains(["ZoneRedundant", "SameZone"], var.high_availability_mode)
    error_message = "high_availability_mode must be ZoneRedundant, SameZone, or null."
  }
}

variable "geo_redundant_backup_enabled" {
  description = "Enable geo-redundant backups when supported by the selected region/SKU."
  type        = bool
  default     = true
}

variable "log_analytics_workspace_id" {
  description = "Optional Log Analytics workspace resource ID for PostgreSQL logs and metrics."
  type        = string
  default     = null
  nullable    = true
}

variable "tags" {
  description = "Common Azure resource tags."
  type        = map(string)
  default = {
    Project    = "KoreNet"
    ManagedBy  = "Terraform"
    Compliance = "SARB-POPIA"
  }
}
