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
    key                  = "sa-bank-observers-mssql.tfstate"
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
    DataStore  = "Azure-SQL"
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
  description = "Namespace-scoped rollout access for SA bank edge observers; read-only Secrets for prereq verification, no RBAC mutation."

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
      "Microsoft.ContainerService/managedClusters/secrets/read",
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

# The rollout script's server-side dry-run applies to the kubeconfig context
# namespace, which inside the executor pod resolves to the pod serviceaccount
# namespace ("korenet-copilot"); grant the same rollout scope on both that
# namespace and default so the gate can run. Server-side dry-run persists
# nothing.
resource "azurerm_role_assignment" "executor_default_namespace_rollout" {
  for_each = toset(["default", "korenet-copilot"])

  scope              = "${data.azurerm_kubernetes_cluster.sa_banks.id}/namespaces/${each.value}"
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

resource "azurerm_virtual_network" "sql" {
  name                = "vnet-korenet-edge-mssql-sa"
  location            = data.azurerm_resource_group.sa_banks.location
  resource_group_name = data.azurerm_resource_group.sa_banks.name
  address_space       = [var.sql_vnet_cidr]
  tags                = local.tags
}

resource "azurerm_subnet" "sql" {
  name                 = "snet-mssql-private-endpoint"
  resource_group_name  = azurerm_virtual_network.sql.resource_group_name
  virtual_network_name = azurerm_virtual_network.sql.name
  address_prefixes     = [var.sql_subnet_cidr]

  private_endpoint_network_policies = "Enabled"
}

resource "azurerm_virtual_network_peering" "sql_to_aks" {
  name                         = "peer-mssql-to-sa-bank-aks"
  resource_group_name          = azurerm_virtual_network.sql.resource_group_name
  virtual_network_name         = azurerm_virtual_network.sql.name
  remote_virtual_network_id    = local.aks_vnet_id
  allow_virtual_network_access = true
}

resource "azurerm_virtual_network_peering" "aks_to_sql" {
  name                         = "peer-sa-bank-aks-to-mssql"
  resource_group_name          = local.aks_vnet_resource_group
  virtual_network_name         = local.aks_vnet_name
  remote_virtual_network_id    = azurerm_virtual_network.sql.id
  allow_virtual_network_access = true
}

resource "azurerm_virtual_network_peering" "sql_to_executor" {
  name                         = "peer-mssql-to-runbook-executor"
  resource_group_name          = azurerm_virtual_network.sql.resource_group_name
  virtual_network_name         = azurerm_virtual_network.sql.name
  remote_virtual_network_id    = local.executor_vnet_id
  allow_virtual_network_access = true
}

resource "azurerm_virtual_network_peering" "executor_to_sql" {
  name                         = "peer-runbook-executor-to-mssql"
  resource_group_name          = local.executor_vnet_resource_group
  virtual_network_name         = local.executor_vnet_name
  remote_virtual_network_id    = azurerm_virtual_network.sql.id
  allow_virtual_network_access = true
}

resource "azurerm_private_dns_zone" "sql" {
  name                = var.sql_private_dns_zone_name
  resource_group_name = data.azurerm_resource_group.sa_banks.name
  tags                = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "sql" {
  name                 = "mssql-zone-to-mssql-vnet"
  private_dns_zone_id  = azurerm_private_dns_zone.sql.id
  virtual_network_id   = azurerm_virtual_network.sql.id
  registration_enabled = false
  tags                 = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "aks" {
  name                 = "mssql-zone-to-sa-bank-aks-vnet"
  private_dns_zone_id  = azurerm_private_dns_zone.sql.id
  virtual_network_id   = local.aks_vnet_id
  registration_enabled = false
  tags                 = local.tags
}

resource "azurerm_private_dns_zone_virtual_network_link" "executor" {
  name                 = "mssql-zone-to-runbook-executor-vnet"
  private_dns_zone_id  = azurerm_private_dns_zone.sql.id
  virtual_network_id   = local.executor_vnet_id
  registration_enabled = false
  tags                 = local.tags
}

resource "azurerm_mssql_server" "observer" {
  name                          = var.sql_server_name
  resource_group_name           = data.azurerm_resource_group.sa_banks.name
  location                      = data.azurerm_resource_group.sa_banks.location
  version                       = "12.0"
  public_network_access_enabled = false
  minimum_tls_version           = "1.2"

  azuread_administrator {
    login_username              = var.sql_admin_principal_name
    object_id                   = var.sql_admin_object_id
    tenant_id                   = var.tenant_id
    azuread_authentication_only = true
  }

  tags = local.tags

  depends_on = [
    azurerm_private_dns_zone_virtual_network_link.sql,
    azurerm_private_dns_zone_virtual_network_link.aks,
    azurerm_private_dns_zone_virtual_network_link.executor,
    azurerm_virtual_network_peering.sql_to_aks,
    azurerm_virtual_network_peering.aks_to_sql,
    azurerm_virtual_network_peering.sql_to_executor,
    azurerm_virtual_network_peering.executor_to_sql,
  ]
}

resource "azurerm_private_endpoint" "sql" {
  name                = "pep-${var.sql_server_name}"
  location            = data.azurerm_resource_group.sa_banks.location
  resource_group_name = data.azurerm_resource_group.sa_banks.name
  subnet_id           = azurerm_subnet.sql.id

  private_service_connection {
    name                           = "psc-${var.sql_server_name}"
    private_connection_resource_id = azurerm_mssql_server.observer.id
    subresource_names              = ["sqlServer"]
    is_manual_connection           = false
  }

  private_dns_zone_group {
    name                 = "pdzg-mssql"
    private_dns_zone_ids = [azurerm_private_dns_zone.sql.id]
  }

  tags = local.tags
}

resource "azurerm_mssql_database" "observer" {
  for_each = local.banks

  name        = each.value.database_name
  server_id   = azurerm_mssql_server.observer.id
  sku_name    = var.sql_database_sku_name
  collation   = var.sql_database_collation
  max_size_gb = var.sql_database_max_size_gb

  tags = local.tags
}

resource "azurerm_monitor_diagnostic_setting" "sql" {
  count = var.log_analytics_workspace_id == null ? 0 : 1

  name                       = "diag-sa-bank-observer-mssql"
  target_resource_id         = "${azurerm_mssql_server.observer.id}/databases/master"
  log_analytics_workspace_id = var.log_analytics_workspace_id

  enabled_log {
    category_group = "allLogs"
  }

  enabled_metric {
    category = "AllMetrics"
  }
}
