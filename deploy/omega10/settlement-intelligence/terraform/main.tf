# KoreNet Omega 10 — Settlement Intelligence Engine infrastructure.
#
# Provisions the SIE workload identity (UAMI + federated credential), the
# Service Bus topics it uses, and the least-privilege role assignments
# (ACR pull, Service Bus sender/receiver, Key Vault secrets user). Existing
# platform resources (RG, AKS, ACR, Service Bus namespace, Key Vault,
# PostgreSQL) are referenced as data sources — this module never recreates
# shared infrastructure.

data "azurerm_resource_group" "rg" {
  name = var.resource_group_name
}

data "azurerm_kubernetes_cluster" "aks" {
  name                = var.aks_cluster_name
  resource_group_name = var.resource_group_name
}

data "azurerm_container_registry" "acr" {
  name                = var.acr_name
  resource_group_name = var.resource_group_name
}

data "azurerm_servicebus_namespace" "sb" {
  name                = var.servicebus_namespace_name
  resource_group_name = var.resource_group_name
}

data "azurerm_key_vault" "kv" {
  name                = var.keyvault_name
  resource_group_name = var.resource_group_name
}

# ---------------------------------------------------------------------------
# Workload identity
# ---------------------------------------------------------------------------
resource "azurerm_user_assigned_identity" "sie" {
  name                = "id-omega10-sie"
  resource_group_name = data.azurerm_resource_group.rg.name
  location            = var.location
  tags                = var.tags
}

resource "azurerm_federated_identity_credential" "sie" {
  name                = "fic-omega10-sie"
  resource_group_name = data.azurerm_resource_group.rg.name
  parent_id           = azurerm_user_assigned_identity.sie.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
  subject             = "system:serviceaccount:${var.k8s_namespace}:${var.k8s_service_account}"
}

# ---------------------------------------------------------------------------
# Service Bus topics
# ---------------------------------------------------------------------------
resource "azurerm_servicebus_topic" "settlement_events" {
  name                      = "settlement-events"
  namespace_id              = data.azurerm_servicebus_namespace.sb.id
  max_size_in_megabytes     = 1024
  default_message_ttl       = "P14D"
  batched_operations_enabled = true
  partitioning_enabled       = false
}

resource "azurerm_servicebus_topic" "settlement_errors" {
  name                      = "korenet-settlement-errors"
  namespace_id              = data.azurerm_servicebus_namespace.sb.id
  max_size_in_megabytes     = 1024
  default_message_ttl       = "P14D"
  batched_operations_enabled = true
}

resource "azurerm_servicebus_subscription" "sie_events_scribe" {
  name               = "korenet-sie-scribe"
  topic_id           = azurerm_servicebus_topic.settlement_events.id
  max_delivery_count = 10
  lock_duration      = "PT30S"
}

# ---------------------------------------------------------------------------
# Role assignments (least privilege)
# ---------------------------------------------------------------------------
resource "azurerm_role_assignment" "acr_pull" {
  scope                = data.azurerm_container_registry.acr.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.sie.principal_id
}

resource "azurerm_role_assignment" "sb_sender" {
  scope                = data.azurerm_servicebus_namespace.sb.id
  role_definition_name = "Azure Service Bus Data Sender"
  principal_id         = azurerm_user_assigned_identity.sie.principal_id
}

resource "azurerm_role_assignment" "sb_receiver" {
  scope                = data.azurerm_servicebus_namespace.sb.id
  role_definition_name = "Azure Service Bus Data Receiver"
  principal_id         = azurerm_user_assigned_identity.sie.principal_id
}

resource "azurerm_role_assignment" "kv_secrets_user" {
  scope                = data.azurerm_key_vault.kv.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.sie.principal_id
}
