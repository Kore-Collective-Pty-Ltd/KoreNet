variable "resource_group_name" {
  description = "Resource group name"
  type        = string
}

variable "location" {
  description = "Azure region"
  type        = string
}

variable "environment" {
  description = "Environment name"
  type        = string
}

variable "aks_name" {
  description = "AKS cluster name"
  type        = string
}

variable "aks_subnet_id" {
  description = "AKS subnet ID"
  type        = string
}

variable "admin_authorized_ip_ranges" {
  description = "IP ranges authorized for AKS API server"
  type        = list(string)
}

variable "aks_sku_tier" {
  description = "AKS SKU tier"
  type        = string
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
}

variable "dns_zone_id" {
  description = "DNS zone ID for role assignment"
  type        = string
}
