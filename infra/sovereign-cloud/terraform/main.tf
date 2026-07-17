// KoreNet Sovereign Cloud — Terraform (portable/multi-cloud path; mirrors bicep/).
// Deploy one stack per sovereign region; front globally with Azure Front Door.

locals {
  tags = {
    environment = var.environment
    platform    = "korenet-sovereign"
  }
  unique = substr(sha256(azurerm_resource_group.this.id), 0, 6)
}

resource "azurerm_resource_group" "this" {
  name     = "${var.name_prefix}-${var.environment}-rg"
  location = var.location
  tags     = local.tags
}

# -- Data residency: deny resources outside approved regions -------------------
resource "azurerm_resource_group_policy_assignment" "residency" {
  name                 = "korenet-data-residency"
  resource_group_id    = azurerm_resource_group.this.id
  display_name         = "KoreNet data residency (${var.environment})"
  # Built-in "Allowed locations" policy definition.
  policy_definition_id = "/providers/Microsoft.Authorization/policyDefinitions/e56962a6-4747-49cd-b67b-bf8b01975c4c"
  parameters = jsonencode({
    listOfAllowedLocations = { value = var.allowed_locations }
  })
}

# -- Observability -------------------------------------------------------------
resource "azurerm_log_analytics_workspace" "law" {
  name                = "${var.name_prefix}-law"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "PerGB2018"
  retention_in_days   = 90
  tags                = local.tags
}

resource "azurerm_application_insights" "appi" {
  name                = "${var.name_prefix}-appi"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  workspace_id        = azurerm_log_analytics_workspace.law.id
  application_type    = "web"
  tags                = local.tags
}

# -- Container registry (geo-replicated) --------------------------------------
resource "azurerm_container_registry" "acr" {
  name                   = "${var.name_prefix}acr${local.unique}"
  resource_group_name    = azurerm_resource_group.this.name
  location               = azurerm_resource_group.this.location
  sku                    = "Premium"
  admin_enabled          = false
  zone_redundancy_enabled = true

  dynamic "georeplications" {
    for_each = var.acr_replica_locations
    content {
      location                = georeplications.value
      zone_redundancy_enabled = true
    }
  }
  tags = local.tags
}

# -- Key Vault -----------------------------------------------------------------
resource "azurerm_key_vault" "kv" {
  name                       = substr("${var.name_prefix}kv${local.unique}", 0, 24)
  location                   = azurerm_resource_group.this.location
  resource_group_name        = azurerm_resource_group.this.name
  tenant_id                  = var.tenant_id
  sku_name                   = "standard"
  enable_rbac_authorization  = true
  purge_protection_enabled   = true
  soft_delete_retention_days = 90
  tags                       = local.tags
}

# -- Service Bus + doctrine topics --------------------------------------------
resource "azurerm_servicebus_namespace" "sb" {
  name                = "${var.name_prefix}-sb-${local.unique}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "Premium"
  capacity            = 1
  tags                = local.tags
}

resource "azurerm_servicebus_topic" "topics" {
  for_each = toset([
    "korenet-payment-errors",
    "korenet-settlement-errors",
    "korenet-compliance-errors",
    "korenet-infrastructure-errors",
    "korenet-vault-errors",
    "sentinel-events",
    "korenet-github-events",
    "korenet-graph-events",
  ])
  name                                    = each.value
  namespace_id                            = azurerm_servicebus_namespace.sb.id
  default_message_ttl                     = "P14D"
  requires_duplicate_detection            = true
  duplicate_detection_history_time_window = "PT10M"
  support_ordering                        = true
}

# -- Event Hub + Event Grid ----------------------------------------------------
resource "azurerm_eventhub_namespace" "eh" {
  name                = "${var.name_prefix}-eh-${local.unique}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  sku                 = "Standard"
  capacity            = 1
  tags                = local.tags
}

resource "azurerm_eventhub" "events" {
  name                = "korenet-events"
  namespace_id        = azurerm_eventhub_namespace.eh.id
  partition_count     = 4
  message_retention   = 7
}

resource "azurerm_eventgrid_topic" "eg" {
  name                = "${var.name_prefix}-eg-${local.unique}"
  location            = azurerm_resource_group.this.location
  resource_group_name = azurerm_resource_group.this.name
  tags                = local.tags
}

# -- Redis (short-term memory) -------------------------------------------------
resource "azurerm_redis_cache" "redis" {
  name                          = "${var.name_prefix}-redis-${local.unique}"
  location                      = azurerm_resource_group.this.location
  resource_group_name           = azurerm_resource_group.this.name
  capacity                      = 1
  family                        = "C"
  sku_name                      = "Standard"
  non_ssl_port_enabled          = false
  minimum_tls_version           = "1.2"
  tags                          = local.tags
}

# -- PostgreSQL Flexible Server (Entra-only, passwordless) ---------------------
resource "azurerm_postgresql_flexible_server" "pg" {
  name                          = "${var.name_prefix}-pg-${local.unique}"
  location                      = azurerm_resource_group.this.location
  resource_group_name           = azurerm_resource_group.this.name
  version                       = "16"
  storage_mb                    = 131072
  sku_name                      = "GP_Standard_D2ds_v5"
  backup_retention_days         = 35
  geo_redundant_backup_enabled  = true
  zone                          = "1"

  authentication {
    active_directory_auth_enabled = true
    password_auth_enabled         = false
    tenant_id                     = var.tenant_id
  }
  tags = local.tags
}

resource "azurerm_postgresql_flexible_server_active_directory_administrator" "admin" {
  server_name         = azurerm_postgresql_flexible_server.pg.name
  resource_group_name = azurerm_resource_group.this.name
  tenant_id           = var.tenant_id
  object_id           = var.aad_admin_object_id
  principal_name      = var.aad_admin_name
  principal_type      = "Group"
}

resource "azurerm_postgresql_flexible_server_database" "korenet" {
  name      = "korenet"
  server_id = azurerm_postgresql_flexible_server.pg.id
  charset   = "UTF8"
  collation = "en_US.utf8"
}

# -- Azure OpenAI (chat + embeddings, Entra-only) ------------------------------
resource "azurerm_cognitive_account" "openai" {
  name                  = "${var.name_prefix}-oai-${local.unique}"
  location              = azurerm_resource_group.this.location
  resource_group_name   = azurerm_resource_group.this.name
  kind                  = "OpenAI"
  sku_name              = "S0"
  custom_subdomain_name = "${var.name_prefix}-oai-${local.unique}"
  local_auth_enabled    = false
  tags                  = local.tags
}

resource "azurerm_cognitive_deployment" "embedding" {
  name                 = "text-embedding-3-large"
  cognitive_account_id = azurerm_cognitive_account.openai.id
  model {
    format  = "OpenAI"
    name    = "text-embedding-3-large"
    version = "1"
  }
  sku {
    name     = "Standard"
    capacity = 50
  }
}

resource "azurerm_cognitive_deployment" "chat" {
  name                 = "gpt-4o"
  cognitive_account_id = azurerm_cognitive_account.openai.id
  model {
    format  = "OpenAI"
    name    = "gpt-4o"
    version = "2024-08-06"
  }
  sku {
    name     = "Standard"
    capacity = 50
  }
  depends_on = [azurerm_cognitive_deployment.embedding]
}

# -- AKS (Workload Identity + Azure RBAC) --------------------------------------
resource "azurerm_kubernetes_cluster" "aks" {
  name                      = "${var.name_prefix}-aks"
  location                  = azurerm_resource_group.this.location
  resource_group_name       = azurerm_resource_group.this.name
  dns_prefix                = "${var.name_prefix}-${var.environment}"
  oidc_issuer_enabled       = true
  workload_identity_enabled = true
  local_account_disabled    = true
  role_based_access_control_enabled = true
  automatic_upgrade_channel = "stable"

  default_node_pool {
    name                 = "system"
    vm_size              = "Standard_D4s_v5"
    node_count           = 3
    zones                = ["1", "2", "3"]
    only_critical_addons_enabled = true
    os_sku               = "AzureLinux"
  }

  identity {
    type = "SystemAssigned"
  }

  azure_active_directory_role_based_access_control {
    azure_rbac_enabled = true
  }

  network_profile {
    network_plugin      = "azure"
    network_plugin_mode = "overlay"
    network_policy      = "cilium"
    load_balancer_sku   = "standard"
  }

  oms_agent {
    log_analytics_workspace_id = azurerm_log_analytics_workspace.law.id
  }
  tags = local.tags
}

resource "azurerm_kubernetes_cluster_node_pool" "user" {
  name                  = "user"
  kubernetes_cluster_id = azurerm_kubernetes_cluster.aks.id
  vm_size               = "Standard_D4s_v5"
  auto_scaling_enabled  = true
  min_count             = 2
  max_count             = 10
  zones                 = ["1", "2", "3"]
  os_sku                = "AzureLinux"
}
