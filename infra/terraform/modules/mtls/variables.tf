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

variable "keyvault_uri" {
  description = "Azure Key Vault URI"
  type        = string
}
