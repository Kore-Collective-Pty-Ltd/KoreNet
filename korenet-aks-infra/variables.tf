variable "environment" {
  description = "Environment name (dev, staging, prod)"
  type        = string
  default     = "prod"
}

variable "location" {
  description = "Azure region"
  type        = string
  default     = "australiaeast"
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
  default     = "wildcardcloudcert"
}

variable "admin_authorized_ip_ranges" {
  description = "IP ranges authorized for AKS API server"
  type        = list(string)
  default     = []
}

variable "aks_sku_tier" {
  description = "AKS SKU tier (Free, Standard, or Premium)"
  type        = string
  default     = "Premium"
}

variable "network_address_space" {
  description = "VNet address space"
  type        = list(string)
  default     = ["10.224.0.0/12"]
}

variable "aks_subnet_address_prefix" {
  description = "AKS subnet address prefix"
  type        = list(string)
  default     = ["10.224.0.0/16"]
}

variable "node_pools" {
  description = "AKS node pool configuration"
  type = map(object({
    vm_size             = string
    node_count          = number
    min_count           = number
    max_count           = number
    zones               = list(string)
    labels              = map(string)
    taints              = list(string)
    enable_auto_scaling = bool
  }))
  default = {
    systempool = {
      vm_size             = "Standard_D4s_v3"
      node_count          = 3
      min_count           = 3
      max_count           = 5
      zones               = ["1", "2", "3"]
      labels              = { "role" = "system" }
      taints              = []
      enable_auto_scaling = false
    }
    newnodepool1 = {
      vm_size             = "Standard_D4s_v3"
      node_count          = 3
      min_count           = 3
      max_count           = 5
      zones               = ["1", "2", "3"]
      labels              = { "role" = "general" }
      taints              = []
      enable_auto_scaling = false
    }
    nodepool5 = {
      vm_size             = "Standard_D4s_v3"
      node_count          = 3
      min_count           = 3
      max_count           = 5
      zones               = ["1", "2", "3"]
      labels              = { "role" = "general" }
      taints              = []
      enable_auto_scaling = false
    }
    mainpool = {
      vm_size             = "Standard_D8s_v3"
      node_count          = 10
      min_count           = 10
      max_count           = 15
      zones               = ["1", "2", "3"]
      labels              = { "role" = "core" }
      taints              = []
      enable_auto_scaling = false
    }
    newpool = {
      vm_size             = "Standard_D8s_v3"
      node_count          = 10
      min_count           = 10
      max_count           = 15
      zones               = ["1", "2", "3"]
      labels              = { "role" = "workload" }
      taints              = []
      enable_auto_scaling = false
    }
    addpool1 = {
      vm_size             = "Standard_D8s_v3"
      node_count          = 10
      min_count           = 10
      max_count           = 15
      zones               = ["1", "2", "3"]
      labels              = { "role" = "workload" }
      taints              = []
      enable_auto_scaling = false
    }
    addpool2 = {
      vm_size             = "Standard_D8s_v3"
      node_count          = 10
      min_count           = 10
      max_count           = 15
      zones               = ["1", "2", "3"]
      labels              = { "role" = "workload" }
      taints              = []
      enable_auto_scaling = false
    }
    bytescache = {
      vm_size             = "Standard_E8s_v3"
      node_count          = 10
      min_count           = 10
      max_count           = 15
      zones               = ["1", "2", "3"]
      labels              = { "role" = "cache" }
      taints              = []
      enable_auto_scaling = false
    }
    newpoolv2 = {
      vm_size             = "Standard_E16s_v3"
      node_count          = 10
      min_count           = 10
      max_count           = 15
      zones               = ["1", "2", "3"]
      labels              = { "role" = "validator" }
      taints              = []
      enable_auto_scaling = false
    }
    scalepool1 = {
      vm_size             = "Standard_D4s_v3"
      node_count          = 10
      min_count           = 10
      max_count           = 20
      zones               = ["1", "2", "3"]
      labels              = { "role" = "scale" }
      taints              = []
      enable_auto_scaling = false
    }
    dsv2pool = {
      vm_size             = "Standard_DS2_v2"
      node_count          = 10
      min_count           = 10
      max_count           = 15
      zones               = ["1", "2", "3"]
      labels              = { "role" = "general" }
      taints              = []
      enable_auto_scaling = false
    }
    bitcoincore = {
      vm_size             = "Standard_D2s_v3"
      node_count          = 2
      min_count           = 2
      max_count           = 5
      zones               = ["1", "2", "3"]
      labels              = { "dedicated" = "bitcoin-core" }
      taints              = ["dedicated=bitcoin-core:NoSchedule"]
      enable_auto_scaling = false
    }
    btccore2 = {
      vm_size             = "Standard_D2s_v3"
      node_count          = 1
      min_count           = 1
      max_count           = 10
      zones               = ["1", "2", "3"]
      labels              = { "dedicated" = "bitcoin-core" }
      taints              = ["dedicated=bitcoin-core:NoSchedule"]
      enable_auto_scaling = true
    }
  }
}
