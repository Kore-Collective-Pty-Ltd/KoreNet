# KoreNet Omega 10 — Treasury Operating System infrastructure.
# Workload identity + federated credential, a dedicated settlement-events
# subscription for TOS consumers, and least-privilege role assignments.
# Existing shared resources are referenced as data sources.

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

resource "azurerm_user_assigned_identity" "tos" {
  name                = "id-omega10-tos"
  resource_group_name = data.azurerm_resource_group.rg.name
  location            = var.location
  tags                = var.tags
}

resource "azurerm_federated_identity_credential" "tos" {
  name                = "fic-omega10-tos"
  resource_group_name = data.azurerm_resource_group.rg.name
  parent_id           = azurerm_user_assigned_identity.tos.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
  subject             = "system:serviceaccount:${var.k8s_namespace}:${var.k8s_service_account}"
}

# TOS emits treasury events onto the existing settlement-events topic; declare a
# dedicated subscription for downstream consumers (analytics / SIE liquidity).
data "azurerm_servicebus_topic" "settlement_events" {
  name         = "settlement-events"
  namespace_id = data.azurerm_servicebus_namespace.sb.id
}

resource "azurerm_servicebus_subscription" "tos_events" {
  name               = "korenet-tos-consumer"
  topic_id           = data.azurerm_servicebus_topic.settlement_events.id
  max_delivery_count = 10
  lock_duration      = "PT30S"
}

resource "azurerm_role_assignment" "acr_pull" {
  scope                = data.azurerm_container_registry.acr.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.tos.principal_id
}

resource "azurerm_role_assignment" "sb_sender" {
  scope                = data.azurerm_servicebus_namespace.sb.id
  role_definition_name = "Azure Service Bus Data Sender"
  principal_id         = azurerm_user_assigned_identity.tos.principal_id
}

resource "azurerm_role_assignment" "sb_receiver" {
  scope                = data.azurerm_servicebus_namespace.sb.id
  role_definition_name = "Azure Service Bus Data Receiver"
  principal_id         = azurerm_user_assigned_identity.tos.principal_id
}

resource "azurerm_role_assignment" "kv_secrets_user" {
  scope                = data.azurerm_key_vault.kv.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.tos.principal_id
}
