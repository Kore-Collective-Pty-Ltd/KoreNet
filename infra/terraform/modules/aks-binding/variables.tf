variable "resource_group_name" {
  description = "Azure resource group name"
  type        = string
}

variable "location" {
  description = "Azure region"
  type        = string
}

variable "aks_cluster_name" {
  description = "AKS cluster name"
  type        = string
}

variable "acr_name" {
  description = "Azure Container Registry name"
  type        = string
}

variable "keyvault_name" {
  description = "Azure Key Vault name"
  type        = string
}

# Note: App Insights, Service Bus, Cosmos, SQL variables removed - use Azure managed services directly
