# KoreNet Omega 40 — Corridor Performance Intelligence infrastructure.
# Workload identity + federated credential, a sentinel-events subscription for
# CORRIDOR consumers, and least-privilege role assignments. Existing shared
# resources are referenced as data sources.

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

resource "azurerm_user_assigned_identity" "corridor" {
  name                = "id-omega40-corridor"
  resource_group_name = data.azurerm_resource_group.rg.name
  location            = var.location
  tags                = var.tags
}

resource "azurerm_federated_identity_credential" "corridor" {
  name                = "fic-omega40-corridor"
  resource_group_name = data.azurerm_resource_group.rg.name
  parent_id           = azurerm_user_assigned_identity.corridor.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
  subject             = "system:serviceaccount:${var.k8s_namespace}:${var.k8s_service_account}"
}

# CORRIDOR routes all errors to the shared infrastructure error topic.
data "azurerm_servicebus_topic" "infrastructure_errors" {
  name         = "korenet-infrastructure-errors"
  namespace_id = data.azurerm_servicebus_namespace.sb.id
}

# CORRIDOR emits corridor events onto the existing sentinel-events topic;
# declare a dedicated subscription for downstream consumers.
data "azurerm_servicebus_topic" "sentinel_events" {
  name         = "sentinel-events"
  namespace_id = data.azurerm_servicebus_namespace.sb.id
}

resource "azurerm_servicebus_subscription" "corridor_events" {
  name               = "korenet-corridor-consumer"
  topic_id           = data.azurerm_servicebus_topic.sentinel_events.id
  max_delivery_count = 10
  lock_duration      = "PT30S"
}

resource "azurerm_role_assignment" "acr_pull" {
  scope                = data.azurerm_container_registry.acr.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.corridor.principal_id
}

resource "azurerm_role_assignment" "sb_sender" {
  scope                = data.azurerm_servicebus_namespace.sb.id
  role_definition_name = "Azure Service Bus Data Sender"
  principal_id         = azurerm_user_assigned_identity.corridor.principal_id
}

resource "azurerm_role_assignment" "sb_receiver" {
  scope                = data.azurerm_servicebus_namespace.sb.id
  role_definition_name = "Azure Service Bus Data Receiver"
  principal_id         = azurerm_user_assigned_identity.corridor.principal_id
}

resource "azurerm_role_assignment" "kv_secrets_user" {
  scope                = data.azurerm_key_vault.kv.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.corridor.principal_id
}
