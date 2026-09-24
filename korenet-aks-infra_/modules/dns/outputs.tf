output "dns_zone_id" {
  description = "DNS zone ID"
  value       = azurerm_dns_zone.main.id
}

output "dns_zone_name" {
  description = "DNS zone name"
  value       = azurerm_dns_zone.main.name
}

output "dns_zone_name_servers" {
  description = "DNS zone name servers"
  value       = azurerm_dns_zone.main.name_servers
}
