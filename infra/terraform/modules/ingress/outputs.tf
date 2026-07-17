output "ingress_nginx_installed" {
  description = "Ingress NGINX installation status"
  value       = helm_release.ingress_nginx.status
}

output "ingress_controller_ip" {
  description = "Ingress controller external IP"
  value       = try(data.kubernetes_service.ingress_nginx.status[0].load_balancer[0].ingress[0].ip, "pending")
}

output "api_ingress_name" {
  description = "API ingress resource name"
  value       = kubernetes_ingress_v1.korenet_api.metadata[0].name
}

output "fabric_ingress_name" {
  description = "Fabric Data ingress resource name"
  value       = kubernetes_ingress_v1.fabric_data.metadata[0].name
}

output "treasury_ingress_name" {
  description = "Treasury ingress resource name"
  value       = kubernetes_ingress_v1.treasury.metadata[0].name
}

output "sentinel_ingress_name" {
  description = "Sentinel ingress resource name"
  value       = kubernetes_ingress_v1.sentinel.metadata[0].name
}
