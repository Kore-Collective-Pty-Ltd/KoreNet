# -----------------------------------------------------------------------------
# Required Variables
# -----------------------------------------------------------------------------
variable "rg_name" {
  description = "Name of the resource group"
  type        = string
}

variable "pg_name" {
  description = "Name of the PostgreSQL Flexible Server"
  type        = string
}

variable "pg_admin" {
  description = "Administrator login for PostgreSQL server"
  type        = string
}

variable "pg_admin_password" {
  description = "Administrator password for PostgreSQL server"
  type        = string
  sensitive   = true
}

# -----------------------------------------------------------------------------
# Location and Environment
# -----------------------------------------------------------------------------
variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "australiaeast"
}

variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "common_tags" {
  description = "Common tags to apply to all resources"
  type        = map(string)
  default = {
    Project   = "KoreNet"
    ManagedBy = "Terraform"
  }
}

# -----------------------------------------------------------------------------
# PostgreSQL Server Configuration
# -----------------------------------------------------------------------------
variable "pg_version" {
  description = "PostgreSQL version"
  type        = string
  default     = "14"

  validation {
    condition     = contains(["11", "12", "13", "14", "15", "16"], var.pg_version)
    error_message = "PostgreSQL version must be one of: 11, 12, 13, 14, 15, 16."
  }
}

variable "sku_name" {
  description = "SKU name for PostgreSQL server (e.g., Standard_D4s_v3, GP_Standard_D4s_v3)"
  type        = string
  default     = "GP_Standard_D4s_v3"
}

variable "storage_mb" {
  description = "Storage size in MB (min 32768, max 16777216)"
  type        = number
  default     = 131072 # 128 GB

  validation {
    condition     = var.storage_mb >= 32768 && var.storage_mb <= 16777216
    error_message = "Storage must be between 32768 MB (32 GB) and 16777216 MB (16 TB)."
  }
}

variable "availability_zone" {
  description = "Availability zone for the primary server"
  type        = string
  default     = "1"
}

variable "backup_retention_days" {
  description = "Backup retention period in days (7-35)"
  type        = number
  default     = 14

  validation {
    condition     = var.backup_retention_days >= 7 && var.backup_retention_days <= 35
    error_message = "Backup retention must be between 7 and 35 days."
  }
}

variable "geo_redundant_backup" {
  description = "Enable geo-redundant backups"
  type        = bool
  default     = true
}

# -----------------------------------------------------------------------------
# High Availability
# -----------------------------------------------------------------------------
variable "ha_mode" {
  description = "High availability mode (Disabled, SameZone, ZoneRedundant)"
  type        = string
  default     = "Disabled"

  validation {
    condition     = contains(["Disabled", "SameZone", "ZoneRedundant"], var.ha_mode)
    error_message = "HA mode must be one of: Disabled, SameZone, ZoneRedundant."
  }
}

variable "standby_availability_zone" {
  description = "Availability zone for standby server (required if HA enabled)"
  type        = string
  default     = "2"
}

# -----------------------------------------------------------------------------
# Maintenance Window
# -----------------------------------------------------------------------------
variable "maintenance_window_day" {
  description = "Day of week for maintenance window (0=Sunday, 6=Saturday)"
  type        = number
  default     = 0
}

variable "maintenance_window_hour" {
  description = "Start hour for maintenance window (0-23)"
  type        = number
  default     = 3
}

variable "maintenance_window_minute" {
  description = "Start minute for maintenance window (0-59)"
  type        = number
  default     = 0
}

# -----------------------------------------------------------------------------
# Networking
# -----------------------------------------------------------------------------
variable "enable_private_networking" {
  description = "Enable private networking with VNet integration"
  type        = bool
  default     = false
}

variable "vnet_address_space" {
  description = "Address space for the VNet"
  type        = string
  default     = "10.0.0.0/16"
}

variable "subnet_address_prefix" {
  description = "Address prefix for the PostgreSQL subnet"
  type        = string
  default     = "10.0.1.0/24"
}

variable "allowed_ip_ranges" {
  description = "Map of allowed IP ranges for firewall rules (when not using private networking)"
  type = map(object({
    start = string
    end   = string
  }))
  default = {}
}

# -----------------------------------------------------------------------------
# Database Configuration
# -----------------------------------------------------------------------------
variable "database_name" {
  description = "Name of the database to create"
  type        = string
  default     = "korenet"
}

variable "database_charset" {
  description = "Character set for the database"
  type        = string
  default     = "UTF8"
}

variable "database_collation" {
  description = "Collation for the database"
  type        = string
  default     = "en_US.utf8"
}

# -----------------------------------------------------------------------------
# Replication Settings (for DMS)
# -----------------------------------------------------------------------------
variable "max_replication_slots" {
  description = "Maximum number of replication slots"
  type        = string
  default     = "10"
}

variable "max_wal_senders" {
  description = "Maximum number of WAL sender processes"
  type        = string
  default     = "10"
}

# -----------------------------------------------------------------------------
# Database Migration Service (DMS)
# -----------------------------------------------------------------------------
variable "enable_dms" {
  description = "Enable Azure Database Migration Service"
  type        = bool
  default     = false
}

variable "project_name" {
  description = "Name of the DMS migration project"
  type        = string
  default     = "pg-migration"
}

variable "dms_sku_name" {
  description = "SKU for DMS (Standard_1vCores, Standard_2vCores, Standard_4vCores, Premium_4vCores)"
  type        = string
  default     = "Standard_4vCores"
}

variable "dms_vnet_address_space" {
  description = "Address space for the DMS VNet"
  type        = string
  default     = "10.1.0.0/16"
}

variable "dms_subnet_address_prefix" {
  description = "Address prefix for the DMS subnet"
  type        = string
  default     = "10.1.0.0/24"
}

# -----------------------------------------------------------------------------
# Key Vault
# -----------------------------------------------------------------------------
variable "enable_key_vault" {
  description = "Enable Azure Key Vault for secrets management"
  type        = bool
  default     = true
}

# -----------------------------------------------------------------------------
# Monitoring
# -----------------------------------------------------------------------------
variable "enable_monitoring" {
  description = "Enable monitoring with Log Analytics and alerts"
  type        = bool
  default     = true
}

variable "log_retention_days" {
  description = "Log retention period in days"
  type        = number
  default     = 30
}

variable "cpu_alert_threshold" {
  description = "CPU percentage threshold for alerts"
  type        = number
  default     = 80
}

variable "storage_alert_threshold" {
  description = "Storage percentage threshold for alerts"
  type        = number
  default     = 80
}

variable "connection_alert_threshold" {
  description = "Active connections threshold for alerts"
  type        = number
  default     = 500
}

variable "alert_action_group_id" {
  description = "Action group ID for alert notifications"
  type        = string
  default     = null
}
