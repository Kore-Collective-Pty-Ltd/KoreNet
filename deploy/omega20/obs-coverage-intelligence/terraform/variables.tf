variable "resource_group_name" {
  description = "Resource group holding the shared KoreNet resources."
  type        = string
  default     = "korenetprod"
}

variable "aks_cluster_name" {
  description = "AKS cluster name (source of the OIDC issuer URL)."
  type        = string
  default     = "akskoreneet"
}

variable "acr_name" {
  description = "Azure Container Registry name."
  type        = string
  default     = "korenetsacr"
}

variable "service_bus_namespace_name" {
  description = "Existing Service Bus namespace name."
  type        = string
  default     = "korenet-servicebus-premium"
}

variable "key_vault_name" {
  description = "Existing Key Vault name holding OBS secrets."
  type        = string
  default     = "korenet-kv"
}

variable "k8s_namespace" {
  description = "Kubernetes namespace of the OBS workload."
  type        = string
  default     = "default"
}

variable "k8s_service_account" {
  description = "Kubernetes service account federated to the OBS identity."
  type        = string
  default     = "omega20-obs"
}

variable "tags" {
  description = "Resource tags."
  type        = map(string)
  default = {
    platform  = "korenet-omega20"
    component = "obs-coverage-intelligence"
    tier      = "intelligence"
    managedBy = "terraform"
  }
}
