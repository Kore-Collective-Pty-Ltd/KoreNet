azure_region        = "westeurope"
shard_index         = 9997
shard_size          = 1000
# Real-BIC production-pilot manifests live in inputs-prod/ (committed),
# separate from the gitignored synthetic 46k-bank dumps under inputs/.
inputs_dir          = "../inputs-prod"
manifest_output_dir = "./generated/namespaces/westeurope"

# Real Dutch institutions — 10 NL banks for the westeurope production-pilot.
# Coverage: ING, Rabobank, ABN AMRO, de Volksbank/SNS, Triodos, bunq,
# Van Lanschot, BNG, NWB, DNB.
#
# Distinct tfstate key: banks-tenants/westeurope/shard-9997.tfstate
# to avoid collision with shard-0000 (orphaned synthetic 300-bank rollout
# whose ~74 dangling KV resources remain in the regional KV from the
# prior session — see PR #4827 description for cleanup status).

tags = {
  Project     = "KoreNet"
  Component   = "BankTenant"
  Environment = "production-pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
  Scope       = "real-netherlands"
}
