azure_region        = "southafricanorth"
shard_index         = 9999
shard_size          = 1000
# Real-BIC production-pilot manifests live in inputs-prod/ (committed),
# separate from the gitignored synthetic 46k-bank dumps under inputs/.
inputs_dir          = "../inputs-prod"
manifest_output_dir = "./generated/namespaces/southafricanorth"

# Targeted production-pilot shard: only FNB (FIRNZAJJ) + Standard Bank (SBZAZAJJ).
# Real BIC8 codes, not synthetic. Distinct tfstate key:
#   banks-tenants/southafricanorth/shard-9999.tfstate
# so it does not collide with the broad 312-bank synthetic shard-0000 rollout.

tags = {
  Project     = "KoreNet"
  Component   = "BankTenant"
  Environment = "production-pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
  Scope       = "fnb-stdbank-only"
}
