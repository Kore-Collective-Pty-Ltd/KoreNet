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

variable "appinsights_name" {
  description = "Application Insights name"
  type        = string
}

variable "servicebus_name" {
  description = "Service Bus namespace name"
  type        = string
}

variable "cosmos_name" {
  description = "Cosmos DB account name"
  type        = string
}

variable "sql_server_name" {
  description = "SQL Server name"
  type        = string
}
