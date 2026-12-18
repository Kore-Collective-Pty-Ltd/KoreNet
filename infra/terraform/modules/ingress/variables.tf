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

variable "keyvault_name" {
  description = "Azure Key Vault name for TLS certificates"
  type        = string
}

variable "tenant_id" {
  description = "Azure tenant ID"
  type        = string
}

variable "tls_secret_name" {
  description = "TLS secret name for ingress"
  type        = string
  default     = "korenetcloud"
}
