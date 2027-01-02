variable "bank" {
  description = "Bank record from BicDirectoryDump shard JSON."
  type = object({
    index            = number
    institution_id   = string
    institution_name = string
    swift_bic        = string
    country          = string
    region           = string
    primary_currency = string
    azure_region     = string
    pg_database_name = string
    pg_role_name     = string
    kv_key_name      = string
    k8s_namespace    = string
    corridors        = list(string)
    connector_types  = list(string)
  })
}

variable "mssql_server_id" {
  type        = string
  description = "azurerm_mssql_server id for the regional Azure SQL server (KoreNetProd target)"
}

variable "key_vault_id" {
  description = "Resource id of the regional Key Vault (Premium / HSM)."
  type        = string
}

variable "manifest_output_dir" {
  description = "Local filesystem directory where rendered K8s namespace manifests are emitted."
  type        = string
}

variable "tags" {
  description = "Common tags."
  type        = map(string)
  default     = {}
}

variable "mssql_host" { type = string }
variable "mssql_admin_login" { type = string }
variable "mssql_admin_password" {
  type      = string
  sensitive = true
}
