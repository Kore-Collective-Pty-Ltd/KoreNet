data "azurerm_resource_group" "main" {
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

data "azurerm_key_vault" "config" {
  name                = var.keyvault_name
  resource_group_name = var.resource_group_name
}

data "azurerm_application_insights" "appinsights" {
  name                = var.appinsights_name
  resource_group_name = var.resource_group_name
}

data "azurerm_servicebus_namespace" "servicebus" {
  name                = var.servicebus_name
  resource_group_name = var.resource_group_name
}

data "azurerm_cosmosdb_account" "cosmos" {
  name                = var.cosmos_name
  resource_group_name = var.resource_group_name
}

data "azurerm_mssql_server" "sql" {
  name                = var.sql_server_name
  resource_group_name = var.resource_group_name
}

resource "azurerm_role_assignment" "aks_acr_pull" {
  scope                = data.azurerm_container_registry.acr.id
  role_definition_name = "AcrPull"
  principal_id         = data.azurerm_kubernetes_cluster.aks.kubelet_identity[0].object_id
}

resource "azurerm_role_assignment" "aks_keyvault_secrets" {
  scope                = data.azurerm_key_vault.config.id
  role_definition_name = "Key Vault Secrets User"
  principal_id         = data.azurerm_kubernetes_cluster.aks.kubelet_identity[0].object_id
}

resource "azurerm_role_assignment" "aks_keyvault_certs" {
  scope                = data.azurerm_key_vault.config.id
  role_definition_name = "Key Vault Certificates Officer"
  principal_id         = data.azurerm_kubernetes_cluster.aks.kubelet_identity[0].object_id
}
