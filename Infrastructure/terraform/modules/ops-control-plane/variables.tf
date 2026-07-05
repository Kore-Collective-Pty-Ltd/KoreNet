# Variables for KoreNet Ops Control Plane Terraform Module

variable "resource_group_name" {
  description = "Name of the Azure resource group"
  type        = string
  default     = "korenetprod"
}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "southafricanorth"
}

variable "environment" {
  description = "Environment name (prod, staging, dev)"
  type        = string
  default     = "prod"
  
  validation {
    condition     = contains(["prod", "staging", "dev"], var.environment)
    error_message = "Environment must be one of: prod, staging, dev."
  }
}

variable "key_vault_name" {
  description = "Name of the Azure Key Vault"
  type        = string
  default     = "korenet-kv"
}

variable "sentinel_identity_object_id" {
  description = "Object ID of the Sentinel Worker managed identity for Key Vault access"
  type        = string
  default     = ""
}

variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default = {
    Environment = "Production"
    Project     = "KoreNet"
    Component   = "OpsControlPlane"
    ManagedBy   = "Terraform"
  }
}

variable "servicebus_sku" {
  description = "SKU for Service Bus namespace"
  type        = string
  default     = "Standard"
  
  validation {
    condition     = contains(["Basic", "Standard", "Premium"], var.servicebus_sku)
    error_message = "Service Bus SKU must be one of: Basic, Standard, Premium."
  }
}

variable "storage_replication_type" {
  description = "Replication type for storage accounts"
  type        = string
  default     = "GRS"
  
  validation {
    condition     = contains(["LRS", "GRS", "RAGRS", "ZRS", "GZRS", "RAGZRS"], var.storage_replication_type)
    error_message = "Storage replication type must be one of: LRS, GRS, RAGRS, ZRS, GZRS, RAGZRS."
  }
}

variable "log_retention_days" {
  description = "Number of days to retain logs"
  type        = number
  default     = 90
  
  validation {
    condition     = var.log_retention_days >= 30 && var.log_retention_days <= 730
    error_message = "Log retention must be between 30 and 730 days."
  }
}

variable "logic_app_plan_sku" {
  description = "SKU for Logic App service plan"
  type        = string
  default     = "WS1"
  
  validation {
    condition     = contains(["WS1", "WS2", "WS3"], var.logic_app_plan_sku)
    error_message = "Logic App plan SKU must be one of: WS1, WS2, WS3."
  }
}

variable "fabric_grpc_endpoint" {
  description = "Fabric.Data gRPC endpoint URL"
  type        = string
  default     = "https://fabric.korenet.cloud:443"
}

variable "approval_timeout_minutes" {
  description = "Default timeout for approval workflows in minutes"
  type        = number
  default     = 60
}

variable "alert_threshold_minutes" {
  description = "Threshold for provider silence alerts in minutes"
  type        = number
  default     = 30
}

variable "dual_approval_timeout_minutes" {
  description = "Timeout for dual approval workflows in minutes"
  type        = number
  default     = 30
}
