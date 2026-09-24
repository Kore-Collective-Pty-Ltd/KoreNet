variable "subscription_id" {
  description = "Target Azure subscription id."
  type        = string
  default     = "5ebb02ce-71f3-409b-91d3-e33bd7352b03"
}

variable "azure_region" {
  description = "Azure region (matches a key in banks-by-region/)."
  type        = string
}

variable "shard_index" {
  description = "Zero-based shard index for this region."
  type        = number
}

variable "shard_size" {
  description = "Bank count per shard (must match the dump tool --shard-size)."
  type        = number
  default     = 1000
}

variable "inputs_dir" {
  description = "Root directory of generated BIC inputs."
  type        = string
  default     = "../inputs"
}

variable "region_platform_state_resource_group" {
  description = "RG holding the region-platform state container."
  type        = string
  default     = "korenet-terraform-state"
}

variable "region_platform_state_storage_account" {
  description = "Storage account holding the region-platform state container."
  type        = string
  default     = "korenettfstate"
}

variable "region_platform_state_container" {
  description = "Container name for the region-platform state."
  type        = string
  default     = "banks-region-platform"
}

variable "manifest_output_dir" {
  description = "Directory where rendered K8s namespace manifests are written."
  type        = string
  default     = "./generated/namespaces"
}

variable "tags" {
  description = "Common tags."
  type        = map(string)
  default = {
    Project   = "KoreNet"
    Component = "BankTenant"
    ManagedBy = "Terraform"
  }
}
