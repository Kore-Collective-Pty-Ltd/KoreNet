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

variable "hsm_subnet_id" {
  description = "Subnet ID for HSM network ACLs"
  type        = string
}

variable "tenant_id" {
  description = "Azure AD tenant ID"
  type        = string
}
