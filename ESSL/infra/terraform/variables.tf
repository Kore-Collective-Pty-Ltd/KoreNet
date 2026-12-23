variable "prefix" {
  type    = string
  default = "essl"
}

variable "resource_group_name" {
  type    = string
  default = "korenetprod"
}

variable "location" {
  type    = string
  default = "southafricanorth"
}

variable "tags" {
  type = map(string)
  default = {
    Environment = "production"
    Project     = "ESSL"
    ManagedBy   = "Terraform"
  }
}

variable "vnet_address_space" {
  type    = list(string)
  default = ["10.100.0.0/16"]
}

variable "aks_cluster_name" {
  type    = string
  default = "akskoreneet"
}

variable "kubernetes_version" {
  type    = string
  default = "1.29"
}

variable "aks_node_count" {
  type    = number
  default = 3
}

variable "aks_node_vm_size" {
  type    = string
  default = "Standard_D4s_v5"
}

variable "acr_name" {
  type    = string
  default = "korenetsacr"
}

variable "pg_admin_username" {
  type      = string
  default   = "esslpgadmin"
  sensitive = true
}

variable "pg_admin_password" {
  type      = string
  sensitive = true
}
