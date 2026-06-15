output "aks_name" {
  description = "AKS cluster name"
  value       = module.aks.aks_name
}

output "aks_resource_group_name" {
  description = "AKS resource group name"
  value       = azurerm_resource_group.main.name
}

output "kube_config" {
  description = "Kubernetes config"
  value       = module.aks.kube_config
  sensitive   = true
}

output "dns_zone_name" {
  description = "Azure DNS zone name"
  value       = module.dns.dns_zone_name
}

output "managed_hsm_id" {
  description = "Managed HSM resource ID"
  value       = module.managed_hsm.managed_hsm_id
}

output "managed_hsm_url" {
  description = "Managed HSM URL"
  value       = module.managed_hsm.managed_hsm_url
}

output "network_resource_group_name" {
  description = "Network resource group name"
  value       = azurerm_resource_group.main.name
}

output "vnet_name" {
  description = "Virtual network name"
  value       = module.network.vnet_name
}
