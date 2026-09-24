output "aks_cluster_name" {
  description = "AKS cluster name"
  value       = module.aks_binding.aks_cluster_name
}

output "aks_resource_group" {
  description = "AKS resource group"
  value       = module.aks_binding.aks_resource_group
}

output "acr_login_server" {
  description = "ACR login server URL"
  value       = module.aks_binding.acr_login_server
}

output "keyvault_uri" {
  description = "Key Vault URI"
  value       = module.aks_binding.keyvault_uri
}

output "ingress_controller_ip" {
  description = "Ingress controller external IP"
  value       = module.ingress.ingress_controller_ip
}

output "korenet_api_url" {
  description = "KoreNet API URL"
  value       = "https://api.korenet.cloud"
}

output "fabric_data_url" {
  description = "Fabric Data gRPC URL"
  value       = "https://fabric.korenet.cloud"
}
