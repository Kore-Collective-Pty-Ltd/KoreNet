# resource "azurerm_dns_zone" "korenet_cloud" {
#   name                = "korenet.cloud"
#   resource_group_name = azurerm_resource_group.korenet.name
#
#   tags = {
#     Environment = "Production"
#     Project     = "KoreNet"
#     ManagedBy   = "Terraform"
#   }
# }

resource "azurerm_dns_a_record" "api" {
  name                = "api"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "hooks" {
  name                = "hooks"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "openbanking" {
  name                = "openbanking"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "settlement" {
  name                = "settlement"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "onboarding" {
  name                = "onboarding"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "lick" {
  name                = "lick"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "pulse" {
  name                = "pulse"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "ids" {
  name                = "ids"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "id" {
  name                = "id"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "values" {
  name                = "values"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "rrr" {
  name                = "rrr"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "sahara" {
  name                = "sahara"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "control" {
  name                = "control"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "monitor" {
  name                = "monitor"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

# DNS management moved to GoDaddy - Azure DNS zone removed
# resource "azurerm_dns_zone" "korenet_vip" {
#   name                = "korenet.vip"
#   resource_group_name = azurerm_resource_group.korenet.name
#
#   tags = {
#     Environment = "Production"
#     Project     = "KoreNet"
#     ManagedBy   = "Terraform"
#   }
# }

resource "azurerm_dns_a_record" "vip_wildcard" {
  name                = "*"
  zone_name           = azurerm_dns_zone.korenet_vip.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

variable "kubernetes_external_ip" {
  description = "External IP address of the Kubernetes ingress controller"
  type        = string
  default     = "172.171.68.151"
}

# DNS outputs disabled - zones moved to GoDaddy
# output "dns_zone_name_servers" {
#   description = "Name servers for the korenet.cloud DNS zone"
#   value       = azurerm_dns_zone.korenet_cloud.name_servers
# }
#
# output "dns_zone_vip_name_servers" {
#   description = "Name servers for the korenet.vip DNS zone"
#   value       = azurerm_dns_zone.korenet_vip.name_servers
# }

resource "azurerm_dns_mx_record" "korenet_mail" {
  name                = "@"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300

  record {
    preference = 0
    exchange   = "korenet-cloud.mail.protection.outlook.com"
  }
}

resource "azurerm_dns_txt_record" "spf" {
  name                = "@"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300

  record {
    value = "v=spf1 include:spf.protection.outlook.com -all"
  }
}

resource "azurerm_dns_a_record" "admin" {
  name                = "admin"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "vault" {
  name                = "vault"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "auth" {
  name                = "auth"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "chain" {
  name                = "chain"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "payments" {
  name                = "payments"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "benjii" {
  name                = "benjii"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "command" {
  name                = "command"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "pay" {
  name                = "pay"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "connect" {
  name                = "connect"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "rails" {
  name                = "rails"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "wealth" {
  name                = "wealth"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "bank" {
  name                = "bank"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "koretreasury" {
  name                = "koreTreasury"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "watchdog" {
  name                = "watchdog"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "doctor" {
  name                = "doctor"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "ledger" {
  name                = "ledger"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "verify" {
  name                = "verify"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "sentinel" {
  name                = "sentinel"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "sentinelapi" {
  name                = "sentinelapi"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "sentinelmobile" {
  name                = "sentinelmobile"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "sentinelweb" {
  name                = "sentinelweb"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "explorer" {
  name                = "explorer"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "audit" {
  name                = "audit"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "bond" {
  name                = "bond"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "crypto" {
  name                = "crypto"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "one" {
  name                = "one"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "docs" {
  name                = "docs"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "charts" {
  name                = "charts"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "service" {
  name                = "service"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "oracle" {
  name                = "oracle"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "korenow" {
  name                = "korenow"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "korehq" {
  name                = "korehq"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "koredex" {
  name                = "koredex"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "exchange" {
  name                = "exchange"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "governance" {
  name                = "governance"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "compliance" {
  name                = "compliance"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_cname_record" "autodiscover" {
  name                = "autodiscover"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300
  record              = "autodiscover.outlook.com"
}

resource "azurerm_dns_ns_record" "ns_delegation_09" {
  name                = "@"
  zone_name           = azurerm_dns_zone.korenet_cloud.name
  resource_group_name = azurerm_resource_group.korenet.name
  ttl                 = 300

  records = [
    "ns1-09.azure-dns.com",
    "ns2-09.azure-dns.net", 
    "ns3-09.azure-dns.org",
    "ns4-09.azure-dns.info"
  ]
}

output "dns_zone_id" {
  description = "ID of the korenet.cloud DNS zone"
  value       = azurerm_dns_zone.korenet_cloud.id
}
