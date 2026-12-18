# Outputs for KoreNet Ops Control Plane Terraform Module

output "servicebus_namespace_id" {
  description = "ID of the Service Bus namespace"
  value       = azurerm_servicebus_namespace.ops.id
}

output "servicebus_namespace_name" {
  description = "Name of the Service Bus namespace"
  value       = azurerm_servicebus_namespace.ops.name
}

output "servicebus_connection_string" {
  description = "Primary connection string for Service Bus namespace"
  value       = azurerm_servicebus_namespace.ops.default_primary_connection_string
  sensitive   = true
}

output "servicebus_topic_id" {
  description = "ID of the sentinel-events Service Bus topic"
  value       = azurerm_servicebus_topic.sentinel_events.id
}

output "servicebus_subscriptions" {
  description = "Map of Service Bus subscription IDs"
  value = {
    sentinel_worker        = azurerm_servicebus_subscription.sentinel_worker.id
    approval_orchestrator  = azurerm_servicebus_subscription.approval_orchestrator.id
    evidence_builder       = azurerm_servicebus_subscription.evidence_builder.id
    crm_automation         = azurerm_servicebus_subscription.crm_automation.id
    freeze_control         = azurerm_servicebus_subscription.freeze_control.id
    reconciliation_router  = azurerm_servicebus_subscription.reconciliation_router.id
  }
}

output "storage_account_id" {
  description = "ID of the ops storage account"
  value       = azurerm_storage_account.ops.id
}

output "storage_account_name" {
  description = "Name of the ops storage account"
  value       = azurerm_storage_account.ops.name
}

output "storage_account_connection_string" {
  description = "Primary connection string for ops storage account"
  value       = azurerm_storage_account.ops.primary_connection_string
  sensitive   = true
}

output "storage_containers" {
  description = "Map of storage container names"
  value = {
    evidence_packs = azurerm_storage_container.evidence_packs.name
    bank_feeds     = azurerm_storage_container.bank_feeds.name
    audit_logs     = azurerm_storage_container.audit_logs.name
  }
}

output "app_insights_id" {
  description = "ID of Application Insights"
  value       = azurerm_application_insights.ops.id
}

output "app_insights_instrumentation_key" {
  description = "Instrumentation key for Application Insights"
  value       = azurerm_application_insights.ops.instrumentation_key
  sensitive   = true
}

output "app_insights_connection_string" {
  description = "Connection string for Application Insights"
  value       = azurerm_application_insights.ops.connection_string
  sensitive   = true
}

output "log_analytics_workspace_id" {
  description = "ID of Log Analytics workspace"
  value       = azurerm_log_analytics_workspace.ops.id
}

output "log_analytics_workspace_name" {
  description = "Name of Log Analytics workspace"
  value       = azurerm_log_analytics_workspace.ops.name
}

output "logic_app_service_plan_id" {
  description = "ID of the Logic App service plan"
  value       = azurerm_service_plan.logic_apps.id
}

output "logic_apps" {
  description = "Map of Logic App details"
  value = {
    transaction_command_center = {
      id       = azurerm_logic_app_standard.transaction_command_center.id
      name     = azurerm_logic_app_standard.transaction_command_center.name
      hostname = azurerm_logic_app_standard.transaction_command_center.default_hostname
    }
    approval_orchestrator = {
      id       = azurerm_logic_app_standard.approval_orchestrator.id
      name     = azurerm_logic_app_standard.approval_orchestrator.name
      hostname = azurerm_logic_app_standard.approval_orchestrator.default_hostname
    }
    bank_feed_ingest = {
      id       = azurerm_logic_app_standard.bank_feed_ingest.id
      name     = azurerm_logic_app_standard.bank_feed_ingest.name
      hostname = azurerm_logic_app_standard.bank_feed_ingest.default_hostname
    }
    provider_status_monitor = {
      id       = azurerm_logic_app_standard.provider_status_monitor.id
      name     = azurerm_logic_app_standard.provider_status_monitor.name
      hostname = azurerm_logic_app_standard.provider_status_monitor.default_hostname
    }
    reconciliation_router = {
      id       = azurerm_logic_app_standard.reconciliation_router.id
      name     = azurerm_logic_app_standard.reconciliation_router.name
      hostname = azurerm_logic_app_standard.reconciliation_router.default_hostname
    }
    evidence_pack_builder = {
      id       = azurerm_logic_app_standard.evidence_pack_builder.id
      name     = azurerm_logic_app_standard.evidence_pack_builder.name
      hostname = azurerm_logic_app_standard.evidence_pack_builder.default_hostname
    }
    crm_case_automation = {
      id       = azurerm_logic_app_standard.crm_case_automation.id
      name     = azurerm_logic_app_standard.crm_case_automation.name
      hostname = azurerm_logic_app_standard.crm_case_automation.default_hostname
    }
    freeze_kill_switch = {
      id       = azurerm_logic_app_standard.freeze_kill_switch.id
      name     = azurerm_logic_app_standard.freeze_kill_switch.name
      hostname = azurerm_logic_app_standard.freeze_kill_switch.default_hostname
    }
  }
}
