locals {
  bank_tags = merge(var.tags, {
    InstitutionId = var.bank.institution_id
    SwiftBic      = var.bank.swift_bic
    Country       = var.bank.country
    BicRegion     = var.bank.region
    AzureRegion   = var.bank.azure_region
    Currency      = var.bank.primary_currency
  })
}

# ---------------------------------------------------------------------------
# Per-bank PostgreSQL role (login) — Terraform creates the role on the
# regional PG flexible server. The schema bootstrap (ledger tables +
# hash-chain triggers) runs as a follow-on apply via the postgresql provider
# in `bank-tenants-root` once the role + database exist.
# ---------------------------------------------------------------------------

resource "random_password" "pg_role" {
  length           = 32
  special          = true
  min_special      = 4
  min_upper        = 4
  min_lower        = 4
  min_numeric      = 4
  override_special = "!@#$%^&*()-_=+"
}

resource "postgresql_role" "bank" {
  name                      = var.bank.pg_role_name
  login                     = true
  password                  = random_password.pg_role.result
  encrypted_password        = true
  create_database           = false
  create_role               = false
  inherit                   = true
  superuser                 = false
  bypass_row_level_security = false

  search_path = ["korenet_ledger", "public"]
}

resource "postgresql_database" "bank" {
  name              = var.bank.pg_database_name
  owner             = postgresql_role.bank.name
  encoding          = "UTF8"
  lc_collate        = "en_US.utf8"
  lc_ctype          = "en_US.utf8"
  connection_limit  = 50
  allow_connections = true

  depends_on = [postgresql_role.bank]
}

# Stash the per-bank PG role password in the regional Key Vault so KoreNet
# services can pull it via Workload Identity. The secret name encodes the
# institution id for retrieval.
resource "azurerm_key_vault_secret" "pg_role_password" {
  name         = "bank-${lower(var.bank.institution_id)}-pg-password"
  value        = random_password.pg_role.result
  key_vault_id = var.key_vault_id

  tags = local.bank_tags
}

# ---------------------------------------------------------------------------
# Per-bank HSM-backed signing key (RSA-HSM 4096) — used by KORS / LICK signing.
# ---------------------------------------------------------------------------

resource "azurerm_key_vault_key" "bank_signing" {
  name         = var.bank.kv_key_name
  key_vault_id = var.key_vault_id
  key_type     = "RSA-HSM"
  key_size     = 4096

  key_opts = [
    "decrypt",
    "encrypt",
    "sign",
    "verify",
    "wrapKey",
    "unwrapKey",
  ]

  tags = local.bank_tags
}

# ---------------------------------------------------------------------------
# Render the Kubernetes namespace manifest for this bank. The driver script
# applies these via `kubectl apply -f` after AKS is ready — keeping Terraform
# state lean (Terraform owns the cloud resources, kubectl owns the workload
# manifests).
# ---------------------------------------------------------------------------

resource "local_file" "k8s_namespace" {
  filename        = "${var.manifest_output_dir}/${var.bank.k8s_namespace}.yaml"
  file_permission = "0644"
  content = yamlencode({
    apiVersion = "v1"
    kind       = "Namespace"
    metadata = {
      name = var.bank.k8s_namespace
      labels = {
        "korenet.cloud/role"           = "bank-tenant"
        "korenet.cloud/institution-id" = lower(var.bank.institution_id)
        "korenet.cloud/swift-bic"      = lower(var.bank.swift_bic)
        "korenet.cloud/country"        = lower(var.bank.country)
        "korenet.cloud/bic-region"     = lower(var.bank.region)
        "korenet.cloud/azure-region"   = var.bank.azure_region
        "korenet.cloud/currency"       = lower(var.bank.primary_currency)
      }
      annotations = {
        "korenet.cloud/institution-name" = var.bank.institution_name
        "korenet.cloud/pg-database"      = var.bank.pg_database_name
        "korenet.cloud/pg-role"          = var.bank.pg_role_name
        "korenet.cloud/kv-key"           = var.bank.kv_key_name
        "korenet.cloud/corridors"        = join(",", var.bank.corridors)
        "korenet.cloud/connector-types"  = join(",", var.bank.connector_types)
      }
    }
  })
}
