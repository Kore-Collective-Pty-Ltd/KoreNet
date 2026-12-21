output "cert_manager_installed" {
  description = "Cert-manager installation status"
  value       = helm_release.cert_manager.status
}

output "mtls_ca_issuer_name" {
  description = "mTLS CA issuer name"
  value       = "korenet-mtls-ca"
}

output "mtls_internal_issuer_name" {
  description = "mTLS internal issuer name"
  value       = "korenet-mtls-internal"
}

output "api_mtls_secret" {
  description = "API mTLS certificate secret name"
  value       = "korenet-api-mtls-secret"
}

output "fabric_mtls_secret" {
  description = "Fabric Data mTLS certificate secret name"
  value       = "fabric-data-mtls-secret"
}

output "treasury_mtls_secret" {
  description = "Treasury mTLS certificate secret name"
  value       = "treasury-mtls-secret"
}

output "sentinel_mtls_secret" {
  description = "Sentinel mTLS certificate secret name"
  value       = "sentinel-mtls-secret"
}
