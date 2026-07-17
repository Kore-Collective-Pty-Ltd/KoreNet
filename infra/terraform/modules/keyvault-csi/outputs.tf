output "csi_driver_installed" {
  description = "CSI secrets store driver installation status"
  value       = helm_release.csi_secrets_store.status
}

output "azure_provider_installed" {
  description = "Azure CSI provider installation status"
  value       = helm_release.csi_azure_provider.status
}

output "secret_provider_class_name" {
  description = "Secret provider class name for application secrets"
  value       = "azure-keyvault-secrets"
}

output "tls_secret_provider_class_name" {
  description = "Secret provider class name for TLS certificates"
  value       = "azure-keyvault-tls"
}
