terraform {
  required_version = ">= 1.0"
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
    cloudflare = {
      source  = "cloudflare/cloudflare"
      version = "~> 4.0"
    }
  }
}

provider "azurerm" {
  features {}
}

provider "cloudflare" {
  email   = var.cloudflare_email
  api_key = var.cloudflare_api_key
}

variable "cloudflare_email" {
  description = "Cloudflare account email"
  type        = string
}

variable "cloudflare_api_key" {
  description = "Cloudflare API key"
  type        = string
  sensitive   = true
}

variable "cloudflare_zone_id" {
  description = "Cloudflare zone ID for korenet.tech"
  type        = string
}

variable "kubernetes_external_ip" {
  description = "External IP address of the Kubernetes ingress controller"
  type        = string
  default     = "51.8.19.83"
}

resource "cloudflare_record" "qhs_api" {
  zone_id = var.cloudflare_zone_id
  name    = "api.qhs"
  value   = var.kubernetes_external_ip
  type    = "A"
  ttl     = 300
  comment = "QHS API endpoint"
}

resource "cloudflare_record" "qhs_freedom" {
  zone_id = var.cloudflare_zone_id
  name    = "freedom.qhs"
  value   = var.kubernetes_external_ip
  type    = "A"
  ttl     = 300
  comment = "QHS Freedom E2E endpoint"
}

resource "cloudflare_record" "qhs_main" {
  zone_id = var.cloudflare_zone_id
  name    = "qhs"
  value   = var.kubernetes_external_ip
  type    = "A"
  ttl     = 300
  comment = "QHS main endpoint"
}

resource "azurerm_dns_zone" "korenet_tech" {
  count               = var.use_azure_dns ? 1 : 0
  name                = "korenet.tech"
  resource_group_name = var.azure_resource_group_name

  tags = {
    Environment = "Production"
    Project     = "QHS"
    ManagedBy   = "Terraform"
  }
}

resource "azurerm_dns_a_record" "qhs_api_azure" {
  count               = var.use_azure_dns ? 1 : 0
  name                = "api.qhs"
  zone_name           = azurerm_dns_zone.korenet_tech[0].name
  resource_group_name = var.azure_resource_group_name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "qhs_freedom_azure" {
  count               = var.use_azure_dns ? 1 : 0
  name                = "freedom.qhs"
  zone_name           = azurerm_dns_zone.korenet_tech[0].name
  resource_group_name = var.azure_resource_group_name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

resource "azurerm_dns_a_record" "qhs_main_azure" {
  count               = var.use_azure_dns ? 1 : 0
  name                = "qhs"
  zone_name           = azurerm_dns_zone.korenet_tech[0].name
  resource_group_name = var.azure_resource_group_name
  ttl                 = 300
  records             = [var.kubernetes_external_ip]
}

variable "use_azure_dns" {
  description = "Whether to use Azure DNS instead of Cloudflare"
  type        = bool
  default     = false
}

variable "azure_resource_group_name" {
  description = "Azure resource group name (required if using Azure DNS)"
  type        = string
  default     = "korenet-production"
}

output "qhs_dns_records" {
  description = "QHS DNS record information"
  value = {
    api_endpoint     = "https://api.qhs.korenet.tech"
    freedom_endpoint = "https://freedom.qhs.korenet.tech"
    main_endpoint    = "https://qhs.korenet.tech"
    external_ip      = var.kubernetes_external_ip
  }
}

output "dns_validation_commands" {
  description = "Commands to validate DNS propagation"
  value = [
    "dig api.qhs.korenet.tech",
    "dig freedom.qhs.korenet.tech", 
    "dig qhs.korenet.tech",
    "curl -k https://api.qhs.korenet.tech/health",
    "curl -k https://freedom.qhs.korenet.tech/health"
  ]
}
