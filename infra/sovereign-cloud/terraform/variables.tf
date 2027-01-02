variable "environment" {
  description = "Environment (dev|staging|prod)."
  type        = string
}

variable "name_prefix" {
  description = "Short, globally-unique lowercase alphanumeric resource name prefix."
  type        = string
  validation {
    condition     = can(regex("^[a-z0-9]{3,12}$", var.name_prefix))
    error_message = "name_prefix must be 3-12 lowercase alphanumeric characters."
  }
}

variable "location" {
  description = "Primary sovereign region."
  type        = string
  default     = "southafricanorth"
}

variable "allowed_locations" {
  description = "Approved sovereign regions (data residency)."
  type        = list(string)
  default     = ["southafricanorth", "southafricawest"]
}

variable "acr_replica_locations" {
  description = "ACR geo-replication target regions (excluding primary)."
  type        = list(string)
  default     = ["southafricawest"]
}

variable "tenant_id" {
  description = "Entra tenant id."
  type        = string
}

variable "aad_admin_object_id" {
  description = "Object id of the Entra admin group for platform RBAC."
  type        = string
}

variable "aad_admin_name" {
  description = "Entra admin group display name."
  type        = string
  default     = "korenet-platform-admins"
}

variable "sql_server_name" {
  description = "Existing approved Azure SQL server; review state cutover before any apply."
  type = string
}
variable "sql_resource_group_name" {
  description = "Resource group of the approved Azure SQL server."
  type = string
}
