variable "ops_location" {
  description = "Azure region for ops superstack resources"
  type        = string
  default     = "southafricanorth"
}

variable "ops_environment" {
  description = "Environment name"
  type        = string
  default     = "production"
}

resource "azurerm_resource_group" "ops" {
  name     = "rg-korenet-ops-${var.ops_environment}"
  location = var.ops_location
}

resource "azurerm_service_plan" "ops" {
  name                = "asp-korenet-ops-${var.ops_environment}"
  resource_group_name = azurerm_resource_group.ops.name
  location            = azurerm_resource_group.ops.location
  os_type             = "Linux"
  sku_name            = "P1v3"
}

resource "azurerm_linux_web_app" "ops_api" {
  name                = "app-korenet-ops-api-${var.ops_environment}"
  resource_group_name = azurerm_resource_group.ops.name
  location            = azurerm_resource_group.ops.location
  service_plan_id     = azurerm_service_plan.ops.id

  site_config {
    always_on        = true
    http2_enabled    = true
    minimum_tls_version = "1.2"

    application_stack {
      docker_registry_url = "https://korenetsaacr.azurecr.io"
      docker_image_name   = "korenet-ops-api:7.7.7"
    }
  }

  app_settings = {
    "KoreOrchestrator__Enabled"                                             = "true"
    "KoreOrchestrator__RequireStepToken"                                    = "true"
    "KoreOrchestrator__TimeoutSeconds"                                      = "10"
    "KoreOrchestrator__ApiBaseUrl"                                          = "https://orchestrator.korenet.cloud"
    "KoreOrchestrator__DegradedModeAllowedForMonitoring"                    = "true"
    "Connectors__DefaultMode"                                               = "DISABLED"
    "ConnectorCertification__MinimumExecutionScore"                         = "85"
    "ConnectorTelemetryScore__RollingWindowMinutes"                         = "240"
    "ConnectorTelemetryScore__MinRollingSlaScoreToStayExecutionEnabled"     = "90"
    "Azure__VaultUri"                                                       = "https://koreconfigsa.vault.azure.net"
  }

  identity {
    type = "SystemAssigned"
  }
}

resource "azurerm_servicebus_namespace" "ops" {
  name                = "korenet-ops-${var.ops_environment}"
  location            = azurerm_resource_group.ops.location
  resource_group_name = azurerm_resource_group.ops.name
  sku                 = "Standard"
}

resource "azurerm_servicebus_queue" "instructions" {
  name         = "korenet-instructions"
  namespace_id = azurerm_servicebus_namespace.ops.id

  max_delivery_count                    = 10
  lock_duration                         = "PT5M"
  default_message_ttl                   = "P14D"
  dead_lettering_on_message_expiration  = true
  requires_duplicate_detection          = true
  duplicate_detection_history_time_window = "PT10M"
}

resource "azurerm_servicebus_queue" "uv_reconciliation" {
  name         = "korenet-uv-reconciliation"
  namespace_id = azurerm_servicebus_namespace.ops.id

  max_delivery_count                    = 10
  lock_duration                         = "PT5M"
  default_message_ttl                   = "P14D"
  dead_lettering_on_message_expiration  = true
  requires_duplicate_detection          = true
  duplicate_detection_history_time_window = "PT10M"
}

resource "azurerm_servicebus_queue" "escalations" {
  name         = "korenet-escalations"
  namespace_id = azurerm_servicebus_namespace.ops.id

  max_delivery_count                    = 5
  lock_duration                         = "PT5M"
  default_message_ttl                   = "P14D"
  dead_lettering_on_message_expiration  = true
  requires_duplicate_detection          = true
  duplicate_detection_history_time_window = "PT10M"
}

output "ops_api_url" {
  value = "https://${azurerm_linux_web_app.ops_api.default_hostname}"
}

output "ops_servicebus_endpoint" {
  value = azurerm_servicebus_namespace.ops.default_primary_connection_string
  sensitive = true
}
