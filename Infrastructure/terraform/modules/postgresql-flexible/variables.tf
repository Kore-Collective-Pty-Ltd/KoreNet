# Variables for Azure PostgreSQL Flexible Server Module

# Required Variables
variable "resource_group_name" {
  description = "Name of the resource group"
  type        = string
}

variable "location" {
  description = "Azure region for the PostgreSQL server"
  type        = string
  default     = "southafricanorth"
}

variable "administrator_login" {
  description = "Administrator login for PostgreSQL"
  type        = string
  default     = "korenet_admin"
}

variable "administrator_password" {
  description = "Administrator password for PostgreSQL"
  type        = string
  sensitive   = true
}

# Server Configuration
variable "server_name" {
  description = "Name of the PostgreSQL server (auto-generated if empty)"
  type        = string
  default     = ""
}

variable "environment" {
  description = "Environment name (production, staging, development)"
  type        = string
  default     = "production"
}

variable "postgresql_version" {
  description = "PostgreSQL version"
  type        = string
  default     = "16"
}

variable "sku_name" {
  description = "SKU name for the PostgreSQL server"
  type        = string
  default     = "GP_Standard_D8ds_v5"
}

variable "storage_mb" {
  description = "Storage size in MB"
  type        = number
  default     = 262144  # 256 GB
}

variable "database_name" {
  description = "Name of the database to create"
  type        = string
  default     = "korenet_fabric"
}

# High Availability
variable "high_availability_enabled" {
  description = "Enable zone-redundant high availability"
  type        = bool
  default     = true
}

variable "availability_zone" {
  description = "Primary availability zone"
  type        = string
  default     = "1"
}

variable "standby_availability_zone" {
  description = "Standby availability zone for HA"
  type        = string
  default     = "2"
}

# Backup Configuration
variable "backup_retention_days" {
  description = "Backup retention period in days"
  type        = number
  default     = 35
}

variable "geo_redundant_backup_enabled" {
  description = "Enable geo-redundant backups"
  type        = bool
  default     = true
}

# Maintenance Window
variable "maintenance_window_day" {
  description = "Day of week for maintenance (0=Sunday)"
  type        = number
  default     = 0
}

variable "maintenance_window_hour" {
  description = "Start hour for maintenance window (UTC)"
  type        = number
  default     = 2
}

variable "maintenance_window_minute" {
  description = "Start minute for maintenance window"
  type        = number
  default     = 0
}

# Network Configuration
variable "delegated_subnet_id" {
  description = "Subnet ID for private endpoint (null for public access)"
  type        = string
  default     = null
}

variable "private_dns_zone_id" {
  description = "Private DNS zone ID for private endpoint"
  type        = string
  default     = null
}

variable "allow_azure_services" {
  description = "Allow Azure services to access the server"
  type        = bool
  default     = true
}

variable "allowed_ip_ranges" {
  description = "Map of allowed IP ranges for firewall rules"
  type = map(object({
    start_ip = string
    end_ip   = string
  }))
  default = {}
}

# Performance Parameters
variable "shared_buffers" {
  description = "shared_buffers parameter (in 8KB pages)"
  type        = string
  default     = "2097152"  # 8GB
}

variable "work_mem" {
  description = "work_mem parameter (in KB)"
  type        = string
  default     = "262144"  # 256MB
}

variable "maintenance_work_mem" {
  description = "maintenance_work_mem parameter (in KB)"
  type        = string
  default     = "1048576"  # 1GB
}

variable "effective_cache_size" {
  description = "effective_cache_size parameter (in 8KB pages)"
  type        = string
  default     = "6291456"  # 24GB
}

variable "max_connections" {
  description = "Maximum number of connections"
  type        = string
  default     = "200"
}

# WAL Configuration
variable "wal_buffers" {
  description = "wal_buffers parameter (in 8KB pages)"
  type        = string
  default     = "8192"  # 64MB
}

variable "max_wal_size" {
  description = "max_wal_size parameter (in MB)"
  type        = string
  default     = "4096"  # 4GB
}

# Autovacuum Settings
variable "autovacuum_max_workers" {
  description = "Maximum autovacuum workers"
  type        = string
  default     = "4"
}

variable "autovacuum_naptime" {
  description = "Autovacuum naptime in seconds"
  type        = string
  default     = "30"
}

# Logging
variable "log_statement" {
  description = "Log statement level (none, ddl, mod, all)"
  type        = string
  default     = "ddl"
}

variable "log_min_duration_statement" {
  description = "Log statements taking longer than this (ms)"
  type        = string
  default     = "1000"
}

variable "timezone" {
  description = "Server timezone"
  type        = string
  default     = "UTC"
}

# Azure AD Authentication
variable "aad_admin_object_id" {
  description = "Azure AD admin object ID"
  type        = string
  default     = ""
}

variable "aad_admin_tenant_id" {
  description = "Azure AD tenant ID"
  type        = string
  default     = ""
}

variable "aad_admin_principal_name" {
  description = "Azure AD admin principal name"
  type        = string
  default     = ""
}

variable "aad_admin_principal_type" {
  description = "Azure AD admin principal type (User, Group, ServicePrincipal)"
  type        = string
  default     = "User"
}

# Tags
variable "tags" {
  description = "Additional tags for resources"
  type        = map(string)
  default     = {}
}
