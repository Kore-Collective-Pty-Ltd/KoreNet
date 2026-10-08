terraform {
  required_version = ">= 1.7.0"

  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "= 5.0.1"
    }
  }

  backend "azurerm" {
    resource_group_name  = "korenet-terraform-state"
    storage_account_name = "korenettfstate"
    container_name       = "edge-nodes"
    key                  = "sa-bank-observers-postgres.tfstate"
    use_azuread_auth     = true
  }
}

provider "azurerm" {
  features {}
  subscription_id = var.subscription_id
  tenant_id       = var.tenant_id
}

data "azurerm_resource_group" "sa_banks" {
  name = var.resource_group_name
}

data "azurerm_kubernetes_cluster" "sa_banks" {
  name                = var.aks_cluster_name
  resource_group_name = data.azurerm_resource_group.sa_banks.name
}

data "azurerm_resource_group" "public_dns" {
  name = var.public_dns_resource_group_name
}

data "azurerm_dns_zone" "public" {
  name                = var.public_dns_zone_name
  resource_group_name = data.azurerm_resource_group.public_dns.name
}

data "azurerm_container_registry" "build" {
  name                = var.container_registry_name
  resource_group_name = var.container_registry_resource_group_name
}

data "azurerm_resource_group" "container_registry" {
  name = var.container_registry_resource_group_name
}

locals {
  banks = {
    absa = {
      namespace                 = "bank-absazajj"
      database_name             = "edge_ledger_absa"
      identity_name             = "id-edge-absa-observer"
      bank_server_identity_name = "id-bank-absa-server"
      role_name                 = "edge-absa-observer"
    }
    standard_bank = {
      namespace                 = "bank-sbzazajj"
      database_name             = "edge_ledger_standard_bank"
      identity_name             = "id-edge-standard-bank-observer"
      bank_server_identity_name = "id-bank-standard-bank-server"
      role_name                 = "edge-standard-bank-observer"
    }
    fnb = {
      namespace                 = "bank-firnzajj"
      database_name             = "edge_ledger_fnb"
      identity_name             = "id-edge-fnb-observer"
      bank_server_identity_name = "id-bank-fnb-server"
      role_name                 = "edge-fnb-observer"
    }
    capitec = {
      namespace                 = "bank-cablzajj"
      database_name             = "edge_ledger_capitec"
      identity_name             = "id-edge-capitec-observer"
      bank_server_identity_name = "id-bank-capitec-server"
      role_name                 = "edge-capitec-observer"
    }
    investec = {
      namespace                 = "bank-iveszajj"
      database_name             = "edge_ledger_investec"
      identity_name             = "id-edge-investec-observer"
      bank_server_identity_name = "id-bank-investec-server"
      role_name                 = "edge-investec-observer"
    }
    nedbank = {
      namespace                 = "bank-nedszajj"
      database_name             = "edge_ledger_nedbank"
      identity_name             = "id-edge-nedbank-observer"
      bank_server_identity_name = "id-bank-nedbank-server"
      role_name                 = "edge-nedbank-observer"
    }
    bidvest = {
      namespace                 = "bank-bidbzajj"
      database_name             = "edge_ledger_bidvest"
      identity_name             = "id-edge-bidvest-observer"
      bank_server_identity_name = "id-bank-bidvest-server"
      role_name                 = "edge-bidvest-observer"
    }
    sbs_eswatini = {
      namespace                 = "bank-sbswszmb"
      database_name             = "edge_ledger_sbs_eswatini"
      identity_name             = "id-edge-sbs-eswatini-observer"
      bank_server_identity_name = "id-bank-sbs-eswatini-server"
      role_name                 = "edge-sbs-eswatini-observer"
    }
    cbe_eswatini = {
      namespace                 = "bank-swazszmb"
      database_name             = "edge_ledger_cbe_eswatini"
      identity_name             = "id-edge-cbe-eswatini-observer"
      bank_server_identity_name = "id-bank-cbe-eswatini-server"
      role_name                 = "edge-cbe-eswatini-observer"
    }
  }

  aks_vnet_id                  = var.aks_vnet_id
  aks_vnet_name                = element(split("/", local.aks_vnet_id), 8)
  aks_vnet_resource_group      = element(split("/", local.aks_vnet_id), 4)
  executor_vnet_id             = var.executor_vnet_id
  executor_vnet_name           = element(split("/", local.executor_vnet_id), 8)
  executor_vnet_resource_group = element(split("/", local.executor_vnet_id), 4)
  workload_identity_issuer     = trimsuffix(data.azurerm_kubernetes_cluster.sa_banks.oidc_issuer_url, "/")

  tags = merge(var.tags, {
    Component  = "SA-Bank-Edge-Observers"
    DataStore  = "Azure-PostgreSQL"
    ShadowMode = "true"
  })
}

resource "azurerm_user_assigned_identity" "observer" {
  for_each = local.banks

  name                = each.value.identity_name
  location            = data.azurerm_resource_group.sa_banks.location
  resource_group_name = data.azurerm_resource_group.sa_banks.name
  tags                = merge(local.tags, { Bank = each.key })
}

resource "azurerm_federated_identity_credential" "observer" {
  for_each = local.banks

  name                      = "fic-${each.key}-korenet-edge"
  user_assigned_identity_id = azurerm_user_assigned_identity.observer[each.key].id
  issuer                    = local.workload_identity_issuer
  subject                   = "system:serviceaccount:${each.value.namespace}:korenet-edge"
  audience                  = ["api://AzureADTokenExchange"]
}

resource "azurerm_user_assigned_identity" "bank_server" {
  for_each = local.banks

  name                = each.value.bank_server_identity_name
  location            = data.azurerm_resource_group.sa_banks.location
  resource_group_name = data.azurerm_resource_group.sa_banks.name
  tags                = merge(local.tags, { Bank = each.key, Component = "BankServer" })
}

resource "azurerm_federated_identity_credential" "bank_server" {
  for_each = local.banks

  name                      = "fic-${each.key}-bank-server"
  user_assigned_identity_id = azurerm_user_assigned_identity.bank_server[each.key].id
  issuer                    = local.workload_identity_issuer
  subject                   = "system:serviceaccount:${each.value.namespace}:korenet-edge-bank-server"
  audience                  = ["api://AzureADTokenExchange"]
}

resource "azurerm_role_assignment" "executor_cluster_user" {
  scope                = data.azurerm_kubernetes_cluster.sa_banks.id
  role_definition_name = "Azure Kubernetes Service Cluster User Role"
  principal_id         = var.runbook_executor_principal_id
  principal_type       = "ServicePrincipal"
}

resource "azurerm_role_definition" "executor_namespace_rollout" {
  name        = uuidv5("url", "https://korenet.cloud/roles/sa-bank-edge-observer-rollout")
  scope       = data.azurerm_resource_group.sa_banks.id
  description = "Namespace-scoped rollout access for SA bank edge observers; excludes Kubernetes Secrets and RBAC mutation."

  permissions {
    actions = [
      "Microsoft.Authorization/*/read",
      "Microsoft.Resources/subscriptions/operationresults/read",
      "Microsoft.Resources/subscriptions/read",
      "Microsoft.Resources/subscriptions/resourceGroups/read",
    ]
    data_actions = [
      "Microsoft.ContainerService/managedClusters/apps/deployments/*",
      "Microsoft.ContainerService/managedClusters/apps/replicasets/read",
      "Microsoft.ContainerService/managedClusters/autoscaling/horizontalpodautoscalers/*",
      "Microsoft.ContainerService/managedClusters/configmaps/*",
      "Microsoft.ContainerService/managedClusters/discovery.k8s.io/endpointslices/read",
      "Microsoft.ContainerService/managedClusters/events.k8s.io/events/read",
      "Microsoft.ContainerService/managedClusters/events/read",
      "Microsoft.ContainerService/managedClusters/namespaces/read",
      "Microsoft.ContainerService/managedClusters/networking.k8s.io/networkpolicies/*",
      "Microsoft.ContainerService/managedClusters/pods/read",
      "Microsoft.ContainerService/managedClusters/policy/poddisruptionbudgets/*",
      "Microsoft.ContainerService/managedClusters/serviceaccounts/*",
      "Microsoft.ContainerService/managedClusters/services/*",
    ]
  }

  assignable_scopes = [data.azurerm_resource_group.sa_banks.id]
}

resource "azurerm_role_assignment" "executor_namespace_rollout" {
  for_each = local.banks

  scope              = "${data.azurerm_kubernetes_cluster.sa_banks.id}/namespaces/${each.value.namespace}"
  role_definition_id = azurerm_role_definition.executor_namespace_rollout.role_definition_resource_id
  principal_id       = var.runbook_executor_principal_id
  principal_type     = "ServicePrincipal"
}

resource "azurerm_role_definition" "executor_bank_dns_a_records" {
  name        = uuidv5("url", "https://korenet.cloud/roles/sa-bank-edge-dns-a-records")
  scope       = data.azurerm_resource_group.public_dns.id
  description = "Manage only DNS A records used by the seven SA bank mTLS gateways."

  permissions {
    actions = [
      "Microsoft.Network/dnsZones/read",
      "Microsoft.Network/dnsZones/A/read",
      "Microsoft.Network/dnsZones/A/write",
      "Microsoft.Network/dnsZones/A/delete",
    ]
  }

  assignable_scopes = [data.azurerm_resource_group.public_dns.id]
}

resource "azurerm_role_assignment" "executor_bank_dns_a_records" {
  scope              = data.azurerm_dns_zone.public.id
  role_definition_id = azurerm_role_definition.executor_bank_dns_a_records.role_definition_resource_id
  principal_id       = var.runbook_executor_principal_id
  principal_type     = "ServicePrincipal"
}

resource "azurerm_role_definition" "executor_acr_quick_build" {
  name        = uuidv5("url", "https://korenet.cloud/roles/sa-bank-edge-acr-quick-build")
  scope       = data.azurerm_resource_group.container_registry.id
  description = "Schedule and observe allowlisted ACR quick builds without registry credentials or task mutation."

  permissions {
    actions = [
      "Microsoft.ContainerRegistry/registries/read",
      "Microsoft.ContainerRegistry/registries/listBuildSourceUploadUrl/action",
      "Microsoft.ContainerRegistry/registries/scheduleRun/action",
      "Microsoft.ContainerRegistry/registries/runs/read",
    ]
  }

  assignable_scopes = [data.azurerm_resource_group.container_registry.id]
}

resource "azurerm_role_assignment" "executor_acr_quick_build" {
  scope              = data.azurerm_container_registry.build.id
  role_definition_id = azurerm_role_definition.executor_acr_quick_build.role_definition_resource_id
  principal_id       = var.runbook_executor_principal_id
  principal_type     = "ServicePrincipal"
}

resource "azurerm_virtual_network" "postgres" {
  name                = "vnet-korenet-edge-postgres-sa"
  location            = data.azurerm_resource_group.sa_banks.location
  resource_group_name = data.azurerm_resource_group.sa_banks.name
  address_space       = [var.postgres_vnet_cidr]
  tags                = local.tags
}

resource "azurerm_subnet" "postgres" {
  name                 = "snet-postgres-flexible-server"
  resource_group_name  = azurerm_virtual_network.postgres.resource_group_name
  virtual_network_name = azurerm_virtual_network.postgres.name
  address_prefixes     = [var.postgres_subnet_cidr]

  delegation {
    name = "postgres-flexible-server"

    service_delegation {
      name    = "Microsoft.DBforPostgreSQL/flexibleServers"
      actions = ["Microsoft.Network/virtualNetworks/subnets/join/action"]
    }
  }
}

resource "azurerm_virtual_network_peering" "postgres_to_aks" {
  name                         = "peer-postgres-to-sa-bank-aks"
  resource_group_name          = azurerm_virtual_network.postgres.resource_group_name
  virtual_network_name         = azurerm_virtual_network.postgres.name
  remote_virtual_network_id    = local.aks_vnet_id
  allow_virtual_network_access = true
}

resource "azurerm_virtual_network_peering" "aks_to_postgres" {
  name                         = "peer-sa-bank-aks-to-postgres"
  resource_group_name          = local.aks_vnet_resource_group
  virtual_network_name         = local.aks_vnet_name
  remote_virtual_network_id    = azurerm_virtual_network.postgres.id
  allow_virtual_network_access = true
}

resource "azurerm_virtual_network_peering" "postgres_to_executor" {
  name                         = "peer-postgres-to-runbook-executor"
  resource_group_name          = azurerm_virtual_network.postgres.resource_group_name
  virtual_network_name         = azurerm_virtual_network.postgres.name
  remote_virtual_network_id    = local.executor_vnet_id
  allow_virtual_network_access = true
}

resource "azurerm_virtual_network_peering" "executor_to_postgres" {
  name                         = "peer-runbook-executor-to-postgres"
  resource_group_name          = local.executor_vnet_resource_group
  virtual_network_name         = local.executor_vnet_name
  remote_virtual_network_id    = azurerm_virtual_network.postgres.id
  allow_virtual_network_access = true
}

resource "azurerm_private_dns_zone" "postgres" {
  name                = var.postgres_private_dns_zone_name
  resource_group_name = data.azurerm_resource_group.sa_banks.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "postgres" {
  name                 = "postgres-zone-to-postgres-vnet"
  private_dns_zone_id  = azurerm_private_dns_zone.postgres.id
  virtual_network_id   = azurerm_virtual_network.postgres.id
  registration_enabled = false
  tags                 = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "aks" {
  name                 = "postgres-zone-to-sa-bank-aks-vnet"
  private_dns_zone_id  = azurerm_private_dns_zone.postgres.id
  virtual_network_id   = local.aks_vnet_id
  registration_enabled = false
  tags                 = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "executor" {
  name                 = "postgres-zone-to-runbook-executor-vnet"
  private_dns_zone_id  = azurerm_private_dns_zone.postgres.id
  virtual_network_id   = local.executor_vnet_id
  registration_enabled = false
  tags                 = local.tags
}

resource "azurerm_postgresql_flexible_server" "observer" {
  name                          = var.postgres_server_name
  resource_group_name           = data.azurerm_resource_group.sa_banks.name
  location                      = data.azurerm_resource_group.sa_banks.location
  version                       = var.postgres_version
  delegated_subnet_id           = azurerm_subnet.postgres.id
  private_dns_zone_id           = azurerm_private_dns_zone.postgres.id
  public_network_access_enabled = false
  sku_name                      = var.postgres_sku_name
  storage_mb                    = var.postgres_storage_mb
  storage_tier                  = var.postgres_storage_tier
  auto_grow_enabled             = true
  backup_retention_days         = 35
  geo_redundant_backup_enabled  = var.geo_redundant_backup_enabled

  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = var.tenant_id
  }

  dynamic "high_availability" {
    for_each = var.high_availability_mode == null ? [] : [var.high_availability_mode]
    content {
      mode = high_availability.value
    }
  }

  maintenance_window {
    day_of_week  = 0
    start_hour   = 2
    start_minute = 0
  }

  lifecycle {
    ignore_changes = [
      zone,
      high_availability[0].standby_availability_zone,
    ]
  }

  tags = local.tags

  depends_on = [
    azurerm_private_dns_zone_virtual_network_link.postgres,
    azurerm_private_dns_zone_virtual_network_link.aks,
    azurerm_private_dns_zone_virtual_network_link.executor,
    azurerm_virtual_network_peering.postgres_to_aks,
    azurerm_virtual_network_peering.aks_to_postgres,
    azurerm_virtual_network_peering.postgres_to_executor,
    azurerm_virtual_network_peering.executor_to_postgres,
  ]
}

resource "azurerm_postgresql_flexible_server_active_directory_administrator" "operator" {
  server_name         = azurerm_postgresql_flexible_server.observer.name
  resource_group_name = azurerm_postgresql_flexible_server.observer.resource_group_name
  tenant_id           = var.tenant_id
  object_id           = var.postgres_admin_object_id
  principal_name      = var.postgres_admin_principal_name
  principal_type      = var.postgres_admin_principal_type
}

resource "azurerm_postgresql_flexible_server_database" "observer" {
  for_each = local.banks

  name      = each.value.database_name
  server_id = azurerm_postgresql_flexible_server.observer.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

resource "azurerm_postgresql_flexible_server_configuration" "azure_extensions" {
  name      = "azure.extensions"
  server_id = azurerm_postgresql_flexible_server.observer.id
  value     = "pgaudit"
}

resource "azurerm_postgresql_flexible_server_configuration" "pgaudit_log" {
  name      = "pgaudit.log"
  server_id = azurerm_postgresql_flexible_server.observer.id
  value     = "ddl,write"

  depends_on = [azurerm_postgresql_flexible_server_configuration.azure_extensions]
}

resource "azurerm_postgresql_flexible_server_configuration" "log_connections" {
  name      = "log_connections"
  server_id = azurerm_postgresql_flexible_server.observer.id
  value     = "on"
}

resource "azurerm_postgresql_flexible_server_configuration" "log_disconnections" {
  name      = "log_disconnections"
  server_id = azurerm_postgresql_flexible_server.observer.id
  value     = "on"
}

resource "azurerm_monitor_diagnostic_setting" "postgres" {
  count = var.log_analytics_workspace_id == null ? 0 : 1

  name                       = "diag-sa-bank-observer-postgres"
  target_resource_id         = azurerm_postgresql_flexible_server.observer.id
  log_analytics_workspace_id = var.log_analytics_workspace_id

  enabled_log {
    category_group = "allLogs"
  }

  enabled_metric {
    category = "AllMetrics"
  }
}
