terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~>3.0"
    }
  }
}

provider "azurerm" {
  features {}
}

resource "azurerm_resource_group" "korenet" {
  name     = "KoreNet-RG"
  location = var.location
}

resource "azurerm_service_plan" "korenet" {
  name                = "KoreNet-ASP"
  resource_group_name = azurerm_resource_group.korenet.name
  location            = azurerm_resource_group.korenet.location
  os_type             = "Windows"
  sku_name            = "P1v3"
}

resource "azurerm_windows_web_app" "webhooks_api" {
  name                = "WebhooksAPI"
  resource_group_name = azurerm_resource_group.korenet.name
  location            = azurerm_service_plan.korenet.location
  service_plan_id     = azurerm_service_plan.korenet.id
  https_only          = true

  site_config {
    always_on                         = true
    use_32_bit_worker                = false
    ftps_state                       = "Disabled"
    minimum_tls_version              = "1.2"
    http2_enabled                    = true
    
    application_stack {
      dotnet_version = "v9.0"
    }
  }

  app_settings = {
    "ASPNETCORE_ENVIRONMENT"           = "Production"
    "WEBSITE_RUN_FROM_PACKAGE"         = "1"
    "JWT__Issuer"                      = "korenet.cloud"
    "JWT__Audience"                    = "api.korenet.cloud"
    "APPLICATIONINSIGHTS_CONNECTION_STRING" = azurerm_application_insights.korenet.connection_string
  }

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_app_service_custom_hostname_binding" "hooks_domain" {
  hostname            = "hooks.korenet.cloud"
  app_service_name    = azurerm_windows_web_app.webhooks_api.name
  resource_group_name = azurerm_resource_group.korenet.name
}

resource "azurerm_app_service_custom_hostname_binding" "api_domain" {
  hostname            = "api.korenet.cloud"
  app_service_name    = azurerm_windows_web_app.webhooks_api.name
  resource_group_name = azurerm_resource_group.korenet.name
}

resource "azurerm_app_service_managed_certificate" "hooks_ssl" {
  custom_hostname_binding_id = azurerm_app_service_custom_hostname_binding.hooks_domain.id
}

resource "azurerm_app_service_managed_certificate" "api_ssl" {
  custom_hostname_binding_id = azurerm_app_service_custom_hostname_binding.api_domain.id
}

resource "azurerm_app_service_certificate_binding" "hooks_ssl_binding" {
  hostname_binding_id = azurerm_app_service_custom_hostname_binding.hooks_domain.id
  certificate_id      = azurerm_app_service_managed_certificate.hooks_ssl.id
  ssl_state           = "SniEnabled"
}

resource "azurerm_app_service_certificate_binding" "api_ssl_binding" {
  hostname_binding_id = azurerm_app_service_custom_hostname_binding.api_domain.id
  certificate_id      = azurerm_app_service_managed_certificate.api_ssl.id
  ssl_state           = "SniEnabled"
}

resource "azurerm_application_insights" "korenet" {
  name                = "WebhooksAPI-insights"
  location            = azurerm_resource_group.korenet.location
  resource_group_name = azurerm_resource_group.korenet.name
  application_type    = "web"
}

resource "azurerm_key_vault" "korenet" {
  name                        = "kv-korenet-${random_string.suffix.result}"
  location                    = azurerm_resource_group.korenet.location
  resource_group_name         = azurerm_resource_group.korenet.name
  enabled_for_disk_encryption = true
  tenant_id                   = data.azurerm_client_config.current.tenant_id
  soft_delete_retention_days  = 7
  purge_protection_enabled    = false

  sku_name = "standard"

  access_policy {
    tenant_id = data.azurerm_client_config.current.tenant_id
    object_id = azurerm_windows_web_app.webhooks_api.identity[0].principal_id

    secret_permissions = [
      "Get",
      "List",
    ]
  }
}

resource "random_string" "suffix" {
  length  = 8
  special = false
  upper   = false
}

data "azurerm_client_config" "current" {}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "East US"
}

variable "kubernetes_external_ip" {
  description = "External IP address of the Kubernetes ingress controller"
  type        = string
  default     = "10.99.167.98"
}

output "app_service_url" {
  value = "https://${azurerm_windows_web_app.webhooks_api.default_hostname}"
}

output "custom_domain_urls" {
  value = [
    "https://hooks.korenet.cloud",
    "https://api.korenet.cloud"
  ]
}

output "application_insights_instrumentation_key" {
  value = azurerm_application_insights.korenet.instrumentation_key
  sensitive = true
}

output "key_vault_name" {
  value = azurerm_key_vault.korenet.name
}
