azure_region        = "ukwest"
shard_index         = 9996
shard_size          = 1000
# Real-BIC production-pilot manifests live in inputs-prod/ (committed),
# separate from the gitignored synthetic 46k-bank dumps under inputs/.
inputs_dir          = "../inputs-prod"
manifest_output_dir = "./generated/namespaces/ukwest"

# Wise Payments Limited (TRWIGB22) — single-tenant real-BIC production pilot
# on the new ukwest regional platform.
#
# Distinct tfstate key: banks-tenants/ukwest/shard-9996.tfstate.

tags = {
  Project     = "KoreNet"
  Component   = "BankTenant"
  Environment = "production-pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
  Scope       = "wise-ukwest"
}
