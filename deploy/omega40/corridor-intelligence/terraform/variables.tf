variable "resource_group_name" {
  type    = string
  default = "korenetprod"
}

variable "location" {
  type    = string
  default = "southafricanorth"
}

variable "aks_cluster_name" {
  type    = string
  default = "akskoreneet"
}

variable "acr_name" {
  type    = string
  default = "korenetsacr"
}

variable "servicebus_namespace_name" {
  type    = string
  default = "korenet-servicebus-premium"
}

variable "keyvault_name" {
  type        = string
  description = "Existing Key Vault holding CORRIDOR secrets."
}

variable "k8s_namespace" {
  type    = string
  default = "default"
}

variable "k8s_service_account" {
  type    = string
  default = "omega40-corridor"
}

variable "tags" {
  type = map(string)
  default = {
    platform  = "korenet-omega40"
    component = "corridor-intelligence"
    tier      = "intelligence"
    managedBy = "terraform"
  }
}
