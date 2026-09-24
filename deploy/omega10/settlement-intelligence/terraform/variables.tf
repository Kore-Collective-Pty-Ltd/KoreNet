variable "resource_group_name" {
  type        = string
  description = "Existing resource group hosting the KoreNet platform."
  default     = "korenetprod"
}

variable "location" {
  type        = string
  description = "Azure region."
  default     = "southafricanorth"
}

variable "aks_cluster_name" {
  type        = string
  description = "AKS cluster name (for OIDC issuer + federated credential)."
  default     = "akskoreneet"
}

variable "acr_name" {
  type        = string
  description = "Azure Container Registry name."
  default     = "korenetsacr"
}

variable "servicebus_namespace_name" {
  type        = string
  description = "Existing Service Bus namespace."
  default     = "korenet-servicebus"
}

variable "keyvault_name" {
  type        = string
  description = "Existing Key Vault holding SIE secrets."
}

variable "postgres_server_name" {
  type        = string
  description = "Existing PostgreSQL flexible server name."
}

variable "k8s_namespace" {
  type        = string
  description = "Kubernetes namespace for the SIE workload."
  default     = "default"
}

variable "k8s_service_account" {
  type        = string
  description = "Kubernetes service account federated to the SIE identity."
  default     = "omega10-sie"
}

variable "tags" {
  type = map(string)
  default = {
    platform  = "korenet-omega10"
    component = "settlement-intelligence"
    tier      = "layer4-settlement"
    managedBy = "terraform"
  }
}
