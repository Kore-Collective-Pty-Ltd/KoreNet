output "korenet_namespace" {
  description = "KoreNet Kubernetes namespace"
  value       = kubernetes_namespace.korenet.metadata[0].name
}

output "korenet_core_release" {
  description = "KoreNet core Helm release name"
  value       = helm_release.korenet_core.name
}

output "bank_overlays_release" {
  description = "Bank overlays Helm release name"
  value       = helm_release.bank_overlays.name
}
