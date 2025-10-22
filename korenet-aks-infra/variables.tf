variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "eastus"
}

variable "resource_group_name" {
  description = "Resource group name"
  type        = string
  default     = "korenet-rg"
}

variable "aks_name" {
  description = "AKS cluster name"
  type        = string
  default     = "korenet-aks"
}

variable "dns_zone_name" {
  description = "Azure DNS zone name"
  type        = string
  default     = "korenetcloud"
}

variable "admin_authorized_ip_ranges" {
  description = "IP ranges authorized for AKS API server"
  type        = list(string)
  default     = []
}

variable "aks_sku_tier" {
  description = "AKS SKU tier (Free or Paid)"
  type        = string
  default     = "Paid"
}

variable "network_address_space" {
  description = "VNet address space"
  type        = list(string)
  default     = ["10.10.0.0/16"]
}

variable "aks_subnet_address_prefix" {
  description = "AKS subnet address prefix"
  type        = list(string)
  default     = ["10.10.1.0/24"]
}

variable "node_pools" {
  description = "AKS node pool configuration"
  type = map(object({
    vm_size    = string
    node_count = number
    zones      = list(string)
    labels     = map(string)
    taints     = list(string)
  }))
  default = {
    systempool = {
      vm_size    = "Standard_D4s_v3"
      node_count = 3
      zones      = ["1", "2", "3"]
      labels     = { "role" = "system" }
      taints     = []
    }
    core = {
      vm_size    = "Standard_E8s_v3"
      node_count = 3
      zones      = ["1", "2", "3"]
      labels     = { "role" = "core" }
      taints     = []
    }
    validators = {
      vm_size    = "Standard_E16s_v3"
      node_count = 7
      zones      = ["1", "2", "3"]
      labels     = { "role" = "validator" }
      taints     = []
    }
    signers = {
      vm_size    = "Standard_D2s_v3"
      node_count = 2
      zones      = ["1", "2", "3"]
      labels     = { "role" = "signer" }
      taints     = ["signer=true:NoSchedule"]
    }
  }
}
