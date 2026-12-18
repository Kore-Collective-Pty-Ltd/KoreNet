# KoreNet Omega 20 — Observability Coverage Intelligence infrastructure (Terraform).
# Workload identity + federated credential, the sentinel-events consumer
# subscription, and least-privilege role assignments over existing shared
# resources (ACR, Service Bus, Key Vault, AKS).

data "azurerm_resource_group" "korenet" {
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
  name                = var.service_bus_namespace_name
  resource_group_name = var.resource_group_name
}

data "azurerm_servicebus_topic" "sentinel_events" {
  name         = "sentinel-events"
  namespace_id = data.azurerm_servicebus_namespace.sb.id
}

data "azurerm_key_vault" "kv" {
  name                = var.key_vault_name
  resource_group_name = var.resource_group_name
}

resource "azurerm_user_assigned_identity" "obs" {
  name                = "id-omega20-obs"
  location            = data.azurerm_resource_group.korenet.location
  resource_group_name = var.resource_group_name
  tags                = var.tags
}

resource "azurerm_federated_identity_credential" "obs" {
  name                = "fic-omega20-obs"
  resource_group_name = var.resource_group_name
  parent_id           = azurerm_user_assigned_identity.obs.id
  audience            = ["api://AzureADTokenExchange"]
  issuer              = data.azurerm_kubernetes_cluster.aks.oidc_issuer_url
  subject             = "system:serviceaccount:${var.k8s_namespace}:${var.k8s_service_account}"
}

resource "azurerm_servicebus_subscription" "obs_consumer" {
  name               = "korenet-obs-consumer"
  topic_id           = data.azurerm_servicebus_topic.sentinel_events.id
  max_delivery_count = 10
  lock_duration      = "PT30S"
}

resource "azurerm_role_assignment" "acr_pull" {
  scope                = data.azurerm_container_registry.acr.id
  role_definition_name = "AcrPull"
  principal_id         = azurerm_user_assigned_identity.obs.principal_id
}

resource "azurerm_role_assignment" "sb_sender" {
  scope                = data.azurerm_servicebus_namespace.sb.id
  role_definition_name = "Azure Service Bus Data Sender"
  principal_id         = azurerm_user_assigned_identity.obs.principal_id
}

resource "azurerm_role_assignment" "sb_receiver" {
  scope                = data.azurerm_servicebus_namespace.sb.id
  role_definition_name = "Azure Service Bus Data Receiver"
  principal_id         = azurerm_user_assigned_identity.obs.principal_id
}

resource "azurerm_role_assignment" "kv_secrets_user" {
  scope                = data.azurerm_key_vault.kv.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = azurerm_user_assigned_identity.obs.principal_id
}
