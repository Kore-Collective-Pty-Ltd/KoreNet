variable "aks_host" {
  description = "AKS API server host"
  type        = string
  sensitive   = true
}

variable "aks_client_certificate" {
  description = "AKS client certificate"
  type        = string
  sensitive   = true
}

variable "aks_client_key" {
  description = "AKS client key"
  type        = string
  sensitive   = true
}

variable "aks_cluster_ca_certificate" {
  description = "AKS cluster CA certificate"
  type        = string
  sensitive   = true
}

variable "acr_login_server" {
  description = "ACR login server URL"
  type        = string
}

variable "keyvault_uri" {
  description = "Key Vault URI"
  type        = string
}

variable "appinsights_connection" {
  description = "Application Insights connection string"
  type        = string
  sensitive   = true
}

variable "servicebus_connection" {
  description = "Service Bus connection string"
  type        = string
  sensitive   = true
}

variable "cosmos_connection" {
  description = "Cosmos DB connection string"
  type        = string
  sensitive   = true
}

variable "sql_connection" {
  description = "SQL Server connection string"
  type        = string
  sensitive   = true
}

variable "tenant_id" {
  description = "Azure tenant ID"
  type        = string
}
