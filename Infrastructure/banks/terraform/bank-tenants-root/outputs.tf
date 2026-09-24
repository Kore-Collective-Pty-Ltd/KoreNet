output "azure_region" {
  value = var.azure_region
}

output "shard_index" {
  value = var.shard_index
}

output "bank_count" {
  value = length(local.banks)
}

output "institution_ids" {
  value = sort([for k, _ in local.banks : k])
}

output "manifest_output_dir" {
  value = var.manifest_output_dir
}
