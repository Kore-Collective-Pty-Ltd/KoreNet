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
  description = "Existing Key Vault holding ASF secrets."
}

variable "k8s_namespace" {
  type    = string
  default = "default"
}

variable "k8s_service_account" {
  type    = string
  default = "omega10-asf"
}

variable "tags" {
  type = map(string)
  default = {
    platform  = "korenet-omega10"
    component = "autonomous-software-factory"
    tier      = "intelligence"
    managedBy = "terraform"
  }
}
