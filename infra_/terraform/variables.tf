variable "resource_group_name" {
  description = "Azure resource group name containing existing resources"
  type        = string
  default     = "korenetprod"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "southafricanorth"
}

variable "aks_cluster_name" {
  description = "Existing AKS cluster name"
  type        = string
  default     = "akskoreneet"
}

variable "acr_name" {
  description = "Existing Azure Container Registry name"
  type        = string
  default     = "ca47886b8668acr"
}

variable "keyvault_name" {
  description = "Existing Azure Key Vault name for application secrets"
  type        = string
  default     = "koreconfigsa"
}

variable "keyvault_certs_name" {
  description = "Existing Azure Key Vault name for TLS certificates"
  type        = string
  default     = "korenet-kv"
}

variable "appinsights_name" {
  description = "Existing Application Insights name"
  type        = string
  default     = "korenetai"
}

variable "servicebus_name" {
  description = "Existing Service Bus namespace name"
  type        = string
  default     = "korenet"
}

variable "cosmos_name" {
  description = "Existing Cosmos DB account name"
  type        = string
  default     = "korenetcosmos"
}

variable "sql_server_name" {
  description = "Existing SQL Server name"
  type        = string
  default     = "koresql0001"
}

variable "tls_secret_name" {
  description = "TLS secret name for ingress"
  type        = string
  default     = "korenetcloud"
}

variable "namespace" {
  description = "Kubernetes namespace for KoreNet deployment"
  type        = string
  default     = "korenet"
}

variable "environment" {
  description = "Environment name"
  type        = string
  default     = "Production"
}

variable "blockchain_mode" {
  description = "Blockchain operation mode"
  type        = string
  default     = "PRODUCTION"
}

variable "image_tag" {
  description = "Container image tag"
  type        = string
  default     = "7.7.7"
}
