# ---------------------------------------------------------------------------
# KoreNet Runtime Service Bus (Premium) + doctrine error-routing topics.
#
# This file is part of the existing `infra/terraform` root module, so it reuses
# the `azurerm` provider and the remote azurerm backend already declared in
# main.tf. The `provider "azurerm" { features {} }` block from the original
# snippet is intentionally omitted here — a Terraform configuration may declare
# a given provider only once, and main.tf already does.
#
# NOTE: apply is gated. Run `terraform plan` and review before any `apply`;
# this creates a billable Premium Service Bus namespace.
# ---------------------------------------------------------------------------

resource "azurerm_resource_group" "korenet" {
  name     = "korenet-rg"
  location = "South Africa North"
}

resource "azurerm_servicebus_namespace" "runtime" {
  name                = "korenet-runtime"
  location            = azurerm_resource_group.korenet.location
  resource_group_name = azurerm_resource_group.korenet.name
  sku                 = "Premium"
  capacity            = 1

  # Security hardening (KoreNet doctrine): enforce modern TLS on the data plane.
  minimum_tls_version = "1.2"

  identity {
    type = "SystemAssigned"
  }
}

# Doctrine error-routing topics — see copilot-instructions.md §7 / AGENTS.md.
# Every caught error is published to the topic mapped to its category.
locals {
  korenet_error_topics = [
    "korenet-payment-errors",        # payment-*
    "korenet-settlement-errors",     # settlement-*
    "korenet-compliance-errors",     # compliance-*
    "korenet-infrastructure-errors", # infra-*
    "korenet-vault-errors",          # vault-* / auth-*
  ]
}

resource "azurerm_servicebus_topic" "errors" {
  for_each     = toset(local.korenet_error_topics)
  name         = each.value
  namespace_id = azurerm_servicebus_namespace.runtime.id

  default_message_ttl                     = "P14D"
  requires_duplicate_detection            = true
  duplicate_detection_history_time_window = "PT10M"
  support_ordering                        = true
}

# One default consumer subscription per error topic. Dead-letter on TTL expiry so
# no error event is silently dropped (NO_SILENT_FAILURES); bounded delivery count
# routes poison messages to the DLQ instead of looping forever.
resource "azurerm_servicebus_subscription" "errors_default" {
  for_each = azurerm_servicebus_topic.errors

  name                                 = "${each.value.name}-consumer"
  topic_id                             = each.value.id
  max_delivery_count                   = 10
  lock_duration                        = "PT30S"
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
}

output "korenet_runtime_servicebus_namespace_id" {
  description = "Resource ID of the KoreNet runtime Service Bus namespace."
  value       = azurerm_servicebus_namespace.runtime.id
}

output "korenet_runtime_servicebus_endpoint" {
  description = "Primary connection string for the KoreNet runtime Service Bus namespace."
  value       = azurerm_servicebus_namespace.runtime.default_primary_connection_string
  sensitive   = true
}
