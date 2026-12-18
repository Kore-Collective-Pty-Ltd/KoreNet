# KoreNet Ops Control Plane Terraform Module
# Provisions Azure resources for Logic Apps, Service Bus, Blob Storage, App Insights, and Key Vault policies

terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
  }
}

# Variables
variable "resource_group_name" {
  description = "Name of the resource group"
  type        = string
  default     = "korenetprod"
}

variable "location" {
  description = "Azure region for resources"
  type        = string
  default     = "southafricanorth"
}

variable "environment" {
  description = "Environment name (prod, staging, dev)"
  type        = string
  default     = "prod"
}

variable "key_vault_name" {
  description = "Name of the Key Vault"
  type        = string
  default     = "korenet-kv"
}

variable "tags" {
  description = "Tags to apply to all resources"
  type        = map(string)
  default = {
    Environment = "Production"
    Project     = "KoreNet"
    Component   = "OpsControlPlane"
    ManagedBy   = "Terraform"
  }
}

# Data sources
data "azurerm_resource_group" "main" {
  name = var.resource_group_name
}

data "azurerm_key_vault" "main" {
  name                = var.key_vault_name
  resource_group_name = var.resource_group_name
}

# Service Bus Namespace
resource "azurerm_servicebus_namespace" "ops" {
  name                = "korenet-ops-servicebus"
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = "Standard"
  tags                = var.tags
}

# Service Bus Topic: sentinel-events
resource "azurerm_servicebus_topic" "sentinel_events" {
  name                = "sentinel-events"
  namespace_id        = azurerm_servicebus_namespace.ops.id
  max_size_in_megabytes = 5120
  default_message_ttl = "P14D"
  enable_partitioning = true
}

# Service Bus Subscriptions
resource "azurerm_servicebus_subscription" "sentinel_worker" {
  name                                 = "sentinel-worker"
  topic_id                             = azurerm_servicebus_topic.sentinel_events.id
  max_delivery_count                   = 10
  lock_duration                        = "PT5M"
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
}

resource "azurerm_servicebus_subscription" "approval_orchestrator" {
  name                                 = "approval-orchestrator"
  topic_id                             = azurerm_servicebus_topic.sentinel_events.id
  max_delivery_count                   = 10
  lock_duration                        = "PT5M"
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
}

resource "azurerm_servicebus_subscription" "evidence_builder" {
  name                                 = "evidence-builder"
  topic_id                             = azurerm_servicebus_topic.sentinel_events.id
  max_delivery_count                   = 10
  lock_duration                        = "PT5M"
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
}

resource "azurerm_servicebus_subscription" "crm_automation" {
  name                                 = "crm-automation"
  topic_id                             = azurerm_servicebus_topic.sentinel_events.id
  max_delivery_count                   = 10
  lock_duration                        = "PT5M"
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
}

resource "azurerm_servicebus_subscription" "freeze_control" {
  name                                 = "freeze-control"
  topic_id                             = azurerm_servicebus_topic.sentinel_events.id
  max_delivery_count                   = 10
  lock_duration                        = "PT5M"
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
}

resource "azurerm_servicebus_subscription" "reconciliation_router" {
  name                                 = "reconciliation-router"
  topic_id                             = azurerm_servicebus_topic.sentinel_events.id
  max_delivery_count                   = 10
  lock_duration                        = "PT5M"
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
}

# Subscription Filters
resource "azurerm_servicebus_subscription_rule" "sentinel_worker_filter" {
  name            = "sentinel-events-filter"
  subscription_id = azurerm_servicebus_subscription.sentinel_worker.id
  filter_type     = "SqlFilter"
  sql_filter      = "eventType IN ('TxnSent', 'ProviderAck', 'ProviderNack', 'BankCreditObserved', 'BankDebitObserved', 'StatementIngested', 'ReconciliationMatched', 'ReconciliationMismatch')"
}

resource "azurerm_servicebus_subscription_rule" "approval_orchestrator_filter" {
  name            = "approval-events-filter"
  subscription_id = azurerm_servicebus_subscription.approval_orchestrator.id
  filter_type     = "SqlFilter"
  sql_filter      = "eventType IN ('ApprovalRequested', 'ApprovalGranted', 'ApprovalRejected')"
}

resource "azurerm_servicebus_subscription_rule" "freeze_control_filter" {
  name            = "freeze-events-filter"
  subscription_id = azurerm_servicebus_subscription.freeze_control.id
  filter_type     = "SqlFilter"
  sql_filter      = "eventType IN ('FreezeActivated', 'FreezeReleased', 'KillSwitchActivated', 'KillSwitchReleased')"
}

# Storage Account for Evidence Packs and Bank Feeds
resource "azurerm_storage_account" "ops" {
  name                     = "korenetopsstorage"
  resource_group_name      = var.resource_group_name
  location                 = var.location
  account_tier             = "Standard"
  account_replication_type = "GRS"
  min_tls_version          = "TLS1_2"
  
  blob_properties {
    versioning_enabled = true
    
    delete_retention_policy {
      days = 365
    }
    
    container_delete_retention_policy {
      days = 90
    }
  }
  
  tags = var.tags
}

# Blob Containers
resource "azurerm_storage_container" "evidence_packs" {
  name                  = "evidence-packs"
  storage_account_name  = azurerm_storage_account.ops.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "bank_feeds" {
  name                  = "bank-feeds"
  storage_account_name  = azurerm_storage_account.ops.name
  container_access_type = "private"
}

resource "azurerm_storage_container" "audit_logs" {
  name                  = "audit-logs"
  storage_account_name  = azurerm_storage_account.ops.name
  container_access_type = "private"
}

# Application Insights
resource "azurerm_application_insights" "ops" {
  name                = "korenet-ops-insights"
  location            = var.location
  resource_group_name = var.resource_group_name
  application_type    = "web"
  retention_in_days   = 90
  
  tags = var.tags
}

# Log Analytics Workspace
resource "azurerm_log_analytics_workspace" "ops" {
  name                = "korenet-ops-logs"
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = "PerGB2018"
  retention_in_days   = 90
  
  tags = var.tags
}

# Key Vault Access Policies for Sentinel Worker
resource "azurerm_key_vault_access_policy" "sentinel" {
  key_vault_id = data.azurerm_key_vault.main.id
  tenant_id    = data.azurerm_key_vault.main.tenant_id
  object_id    = var.sentinel_identity_object_id

  secret_permissions = [
    "Get",
    "List"
  ]
  
  key_permissions = [
    "Get",
    "List"
  ]
}

variable "sentinel_identity_object_id" {
  description = "Object ID of the Sentinel Worker managed identity"
  type        = string
  default     = ""
}

# Logic App Standard Plan
resource "azurerm_service_plan" "logic_apps" {
  name                = "korenet-logic-apps-plan"
  location            = var.location
  resource_group_name = var.resource_group_name
  os_type             = "Windows"
  sku_name            = "WS1"
  
  tags = var.tags
}

# Logic App Storage Account
resource "azurerm_storage_account" "logic_apps" {
  name                     = "korenetlogicapps"
  resource_group_name      = var.resource_group_name
  location                 = var.location
  account_tier             = "Standard"
  account_replication_type = "LRS"
  min_tls_version          = "TLS1_2"
  
  tags = var.tags
}

# Logic App Standard - Transaction Command Center
resource "azurerm_logic_app_standard" "transaction_command_center" {
  name                       = "korenet-txn-command-center"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  app_service_plan_id        = azurerm_service_plan.logic_apps.id
  storage_account_name       = azurerm_storage_account.logic_apps.name
  storage_account_access_key = azurerm_storage_account.logic_apps.primary_access_key
  
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME"     = "node"
    "WEBSITE_NODE_DEFAULT_VERSION" = "~18"
    "fabricGrpcEndpoint"           = "https://fabric.korenet.cloud:443"
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.tags
}

# Logic App Standard - Approval Orchestrator
resource "azurerm_logic_app_standard" "approval_orchestrator" {
  name                       = "korenet-approval-orchestrator"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  app_service_plan_id        = azurerm_service_plan.logic_apps.id
  storage_account_name       = azurerm_storage_account.logic_apps.name
  storage_account_access_key = azurerm_storage_account.logic_apps.primary_access_key
  
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME"     = "node"
    "WEBSITE_NODE_DEFAULT_VERSION" = "~18"
    "fabricGrpcEndpoint"           = "https://fabric.korenet.cloud:443"
    "approvalTimeoutMinutes"       = "60"
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.tags
}

# Logic App Standard - Bank Feed Ingest
resource "azurerm_logic_app_standard" "bank_feed_ingest" {
  name                       = "korenet-bank-feed-ingest"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  app_service_plan_id        = azurerm_service_plan.logic_apps.id
  storage_account_name       = azurerm_storage_account.logic_apps.name
  storage_account_access_key = azurerm_storage_account.logic_apps.primary_access_key
  
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME"     = "node"
    "WEBSITE_NODE_DEFAULT_VERSION" = "~18"
    "fabricGrpcEndpoint"           = "https://fabric.korenet.cloud:443"
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.tags
}

# Logic App Standard - Provider Status Monitor
resource "azurerm_logic_app_standard" "provider_status_monitor" {
  name                       = "korenet-provider-monitor"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  app_service_plan_id        = azurerm_service_plan.logic_apps.id
  storage_account_name       = azurerm_storage_account.logic_apps.name
  storage_account_access_key = azurerm_storage_account.logic_apps.primary_access_key
  
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME"     = "node"
    "WEBSITE_NODE_DEFAULT_VERSION" = "~18"
    "fabricGrpcEndpoint"           = "https://fabric.korenet.cloud:443"
    "alertThresholdMinutes"        = "30"
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.tags
}

# Logic App Standard - Reconciliation Router
resource "azurerm_logic_app_standard" "reconciliation_router" {
  name                       = "korenet-recon-router"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  app_service_plan_id        = azurerm_service_plan.logic_apps.id
  storage_account_name       = azurerm_storage_account.logic_apps.name
  storage_account_access_key = azurerm_storage_account.logic_apps.primary_access_key
  
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME"     = "node"
    "WEBSITE_NODE_DEFAULT_VERSION" = "~18"
    "fabricGrpcEndpoint"           = "https://fabric.korenet.cloud:443"
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.tags
}

# Logic App Standard - Evidence Pack Builder
resource "azurerm_logic_app_standard" "evidence_pack_builder" {
  name                       = "korenet-evidence-builder"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  app_service_plan_id        = azurerm_service_plan.logic_apps.id
  storage_account_name       = azurerm_storage_account.logic_apps.name
  storage_account_access_key = azurerm_storage_account.logic_apps.primary_access_key
  
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME"     = "node"
    "WEBSITE_NODE_DEFAULT_VERSION" = "~18"
    "fabricGrpcEndpoint"           = "https://fabric.korenet.cloud:443"
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.tags
}

# Logic App Standard - CRM Case Automation
resource "azurerm_logic_app_standard" "crm_case_automation" {
  name                       = "korenet-crm-automation"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  app_service_plan_id        = azurerm_service_plan.logic_apps.id
  storage_account_name       = azurerm_storage_account.logic_apps.name
  storage_account_access_key = azurerm_storage_account.logic_apps.primary_access_key
  
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME"     = "node"
    "WEBSITE_NODE_DEFAULT_VERSION" = "~18"
    "fabricGrpcEndpoint"           = "https://fabric.korenet.cloud:443"
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.tags
}

# Logic App Standard - Freeze/Kill Switch Control
resource "azurerm_logic_app_standard" "freeze_kill_switch" {
  name                       = "korenet-freeze-control"
  location                   = var.location
  resource_group_name        = var.resource_group_name
  app_service_plan_id        = azurerm_service_plan.logic_apps.id
  storage_account_name       = azurerm_storage_account.logic_apps.name
  storage_account_access_key = azurerm_storage_account.logic_apps.primary_access_key
  
  app_settings = {
    "FUNCTIONS_WORKER_RUNTIME"     = "node"
    "WEBSITE_NODE_DEFAULT_VERSION" = "~18"
    "fabricGrpcEndpoint"           = "https://fabric.korenet.cloud:443"
    "dualApprovalTimeoutMinutes"   = "30"
  }
  
  identity {
    type = "SystemAssigned"
  }
  
  tags = var.tags
}

# Outputs
output "servicebus_namespace_id" {
  value = azurerm_servicebus_namespace.ops.id
}

output "servicebus_connection_string" {
  value     = azurerm_servicebus_namespace.ops.default_primary_connection_string
  sensitive = true
}

output "storage_account_name" {
  value = azurerm_storage_account.ops.name
}

output "storage_account_connection_string" {
  value     = azurerm_storage_account.ops.primary_connection_string
  sensitive = true
}

output "app_insights_instrumentation_key" {
  value     = azurerm_application_insights.ops.instrumentation_key
  sensitive = true
}

output "app_insights_connection_string" {
  value     = azurerm_application_insights.ops.connection_string
  sensitive = true
}

output "logic_app_urls" {
  value = {
    transaction_command_center = azurerm_logic_app_standard.transaction_command_center.default_hostname
    approval_orchestrator      = azurerm_logic_app_standard.approval_orchestrator.default_hostname
    bank_feed_ingest           = azurerm_logic_app_standard.bank_feed_ingest.default_hostname
    provider_status_monitor    = azurerm_logic_app_standard.provider_status_monitor.default_hostname
    reconciliation_router      = azurerm_logic_app_standard.reconciliation_router.default_hostname
    evidence_pack_builder      = azurerm_logic_app_standard.evidence_pack_builder.default_hostname
    crm_case_automation        = azurerm_logic_app_standard.crm_case_automation.default_hostname
    freeze_kill_switch         = azurerm_logic_app_standard.freeze_kill_switch.default_hostname
  }
}
