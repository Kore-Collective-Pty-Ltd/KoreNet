# LOCKED STATIC IP: 4.157.37.241
# This is the permanent static load balancer IP for all korenet.cloud and korenet.vip domains
# DO NOT CHANGE THIS IP without explicit authorization

locals {
  static_load_balancer_ip = "4.157.37.241"
}

resource "azurerm_dns_zone" "main" {
  name                = var.dns_zone_name
  resource_group_name = var.resource_group_name
}

# Root A record pointing to static load balancer IP
resource "azurerm_dns_a_record" "root" {
  name                = "@"
  zone_name           = azurerm_dns_zone.main.name
  resource_group_name = var.resource_group_name
  ttl                 = 3600
  records             = [local.static_load_balancer_ip]
}

# Wildcard A record pointing to static load balancer IP
resource "azurerm_dns_a_record" "wildcard" {
  name                = "*"
  zone_name           = azurerm_dns_zone.main.name
  resource_group_name = var.resource_group_name
  ttl                 = 3600
  records             = [local.static_load_balancer_ip]
}
