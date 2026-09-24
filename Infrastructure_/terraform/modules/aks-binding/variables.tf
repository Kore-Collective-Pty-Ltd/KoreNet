# KoreNet AKS Binding Module - Variables
# Version: 7.7.7
# All variables support environment variable overrides via TF_VAR_<name>

variable "environment" {
  description = "Environment name (production, staging, development)"
  type        = string
  default     = "production"
  validation {
    condition     = contains(["production", "staging", "development"], var.environment)
    error_message = "Environment must be one of: production, staging, development."
  }
}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "southafricanorth"
}

variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default = {
    Project     = "KoreNet"
    ManagedBy   = "Terraform"
    Version     = "7.7.7"
    Environment = "production"
  }
}

# TLS Certificate Configuration
variable "tls_secret_name_cloud" {
  description = "Name of the TLS secret for *.korenet.cloud domains"
  type        = string
  default     = "korenetcloud"
}

variable "tls_secret_name_vip" {
  description = "Name of the TLS secret for *.korenet.vip domains"
  type        = string
  default     = "korenetvip"
}

# Service Bus Topics Configuration
variable "service_bus_topics" {
  description = "List of Service Bus topics to create/bind"
  type        = list(string)
  default = [
    "ledger-events",
    "sentinel-alerts",
    "artifact-generated",
    "forensic-events",
    "activation-events",
    "genesis-events"
  ]
}

# Database Configuration
variable "sql_database_name" {
  description = "Name of the SQL database for KoreNet ledger"
  type        = string
  default     = "KoreNetLedger"
}

# Kubernetes Namespace Configuration
variable "kubernetes_namespace" {
  description = "Kubernetes namespace for KoreNet deployments"
  type        = string
  default     = "default"
}

variable "service_account_name" {
  description = "Name of the existing Kubernetes service account"
  type        = string
  default     = "Korenet-deploy"
}

# Helm Chart Configuration
variable "helm_chart_version" {
  description = "Version of the KoreNet Helm chart"
  type        = string
  default     = "7.7.7"
}

variable "helm_release_name" {
  description = "Name of the Helm release"
  type        = string
  default     = "korenet"
}

# Bank Profile Configuration
variable "enabled_bank_profiles" {
  description = "List of bank profiles to enable"
  type        = list(string)
  default = [
    "FNB",
    "CAPITEC",
    "ABSA",
    "NEDBANK",
    "STANDARD",
    "HSBC_DE",
    "BARCLAYS",
    "LLOYDS",
    "QNB",
    "CITI",
    "BOFA",
    "JPM",
    "ABNAMRO"
  ]
}

# Artifact Storage Configuration
variable "artifact_storage_path" {
  description = "Path for artifact storage in containers"
  type        = string
  default     = "/data/artifacts"
}

variable "blob_storage_enabled" {
  description = "Enable Azure Blob Storage for artifact replication"
  type        = bool
  default     = false
}

variable "blob_container_name" {
  description = "Name of the blob container for artifacts"
  type        = string
  default     = "korenet-artifacts"
}
