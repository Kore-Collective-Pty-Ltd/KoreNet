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

variable "tenant_id" {
  description = "Azure tenant ID"
  type        = string
}

# Note: Connection strings removed - use Azure Key Vault CSI to inject secrets directly
