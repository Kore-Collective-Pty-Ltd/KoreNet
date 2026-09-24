azure_region        = "westeurope"
shard_index         = 0
shard_size          = 1000
inputs_dir          = "../inputs"
manifest_output_dir = "./generated/namespaces/westeurope"

tags = {
  Project     = "KoreNet"
  Component   = "BankTenant"
  Environment = "pilot"
  ManagedBy   = "Terraform"
  Pilot       = "true"
}
