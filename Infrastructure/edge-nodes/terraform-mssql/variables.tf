variable "subscription_id" {
  description = "Azure subscription containing the SA bank AKS cluster."
  type        = string
  nullable    = false
}

variable "tenant_id" {
  description = "Microsoft Entra tenant used by AKS Workload Identity and Azure SQL authentication."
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
  description = "Object ID of the runbook-executor managed identity granted scoped rollout access."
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
  description = "Full resource ID of the AKS VNet."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[^/]+/providers/Microsoft.Network/virtualNetworks/[^/]+$", var.aks_vnet_id))
    error_message = "aks_vnet_id must be a complete Azure VNet resource ID."
  }
}

variable "executor_vnet_id" {
  description = "Full resource ID of the runbook-executor VNet."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^/subscriptions/[0-9a-fA-F-]{36}/resourceGroups/[^/]+/providers/Microsoft.Network/virtualNetworks/[^/]+$", var.executor_vnet_id))
    error_message = "executor_vnet_id must be a complete Azure VNet resource ID."
  }
}

variable "sql_server_name" {
  description = "Globally unique Azure SQL logical server name."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[a-z0-9][a-z0-9-]{1,61}[a-z0-9]$", var.sql_server_name))
    error_message = "sql_server_name must be a valid 3-63 character Azure SQL server name."
  }
}

variable "sql_admin_object_id" {
  description = "Object ID of the approved Entra user, group, or service principal acting as SQL admin."
  type        = string
  nullable    = false

  validation {
    condition     = can(regex("^[0-9a-fA-F-]{36}$", var.sql_admin_object_id))
    error_message = "sql_admin_object_id must be a GUID."
  }
}

variable "sql_admin_principal_name" {
  description = "Display name of the approved Entra SQL administrator."
  type        = string
  nullable    = false
}

variable "sql_private_dns_zone_name" {
  description = "Private DNS zone for the SA observer Azure SQL server."
  type        = string
  default     = "privatelink.database.windows.net"

  validation {
    condition     = var.sql_private_dns_zone_name == "privatelink.database.windows.net" || endswith(var.sql_private_dns_zone_name, ".database.windows.net")
    error_message = "The private DNS zone must be privatelink.database.windows.net or end with .database.windows.net."
  }
}

variable "sql_vnet_cidr" {
  description = "Non-overlapping address space for the Azure SQL private-endpoint VNet."
  type        = string
  default     = "10.243.0.0/24"
}

variable "sql_subnet_cidr" {
  description = "Private-endpoint subnet within sql_vnet_cidr."
  type        = string
  default     = "10.243.0.0/26"
}

variable "sql_database_sku_name" {
  description = "SKU for each per-bank observer Azure SQL database."
  type        = string
  default     = "Basic"
}

variable "sql_database_collation" {
  description = "Collation for the observer databases."
  type        = string
  default     = "SQL_Latin1_General_CP1_CI_AS"
}

variable "sql_database_max_size_gb" {
  description = "Per-database max size. The Basic SKU caps at 2 GB; raise this together with sql_database_sku_name."
  type        = number
  default     = 2
}

variable "log_analytics_workspace_id" {
  description = "Optional Log Analytics workspace resource ID for Azure SQL logs and metrics."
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
