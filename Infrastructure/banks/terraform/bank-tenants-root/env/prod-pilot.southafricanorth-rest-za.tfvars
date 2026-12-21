azure_region        = "southafricanorth"
shard_index         = 9998
shard_size          = 1000
# Real-BIC production-pilot manifests live in inputs-prod/ (committed),
# separate from the gitignored synthetic 46k-bank dumps under inputs/.
inputs_dir          = "../inputs-prod"
manifest_output_dir = "./generated/namespaces/southafricanorth"

# Rest-of-South-Africa real-BIC pilot — adds 12 ZA institutions beyond
# FNB (shard-9999, FIRNZAJJ) + Standard Bank (shard-9999, SBZAZAJJ).
# Coverage: Nedbank, Absa, Capitec, Investec, African Bank, HSBC ZA,
# Postbank, Discovery Bank, Bidvest, Sasfin, StanChart ZA, SARB.
#
# Distinct tfstate key: banks-tenants/southafricanorth/shard-9998.tfstate
# to avoid collision with shard-9999 (FNB/SBSA) and shard-0000 (synthetic).

tags = {
  Project     = "KoreNet"
  Component   = "BankTenant"
  Environment = "production-pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
  Scope       = "rest-of-south-africa-real"
}
