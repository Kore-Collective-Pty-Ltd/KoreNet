# Treasury Genesis Enforcer Logic App - Terraform Module
# Version: 7.7.7
# Deploys Azure Logic App for Treasury Genesis operational enablement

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

variable "logic_app_name" {
  description = "Name of the Logic App"
  type        = string
  default     = "treasury-genesis-enforcer"
}

variable "lick_validation_endpoint" {
  description = "LICK validation endpoint URL"
  type        = string
  default     = "https://lick.korenet.cloud"
}

variable "service_bus_namespace" {
  description = "Service Bus namespace name"
  type        = string
  default     = "korenet"
}

variable "key_vault_name" {
  description = "Key Vault name for secrets"
  type        = string
  default     = "koreconfigsa"
}

variable "tags" {
  description = "Tags for all resources"
  type        = map(string)
  default = {
    environment = "production"
    application = "korenet"
    module      = "treasury-genesis"
    version     = "7.7.7"
  }
}

# Data sources for existing resources
data "azurerm_resource_group" "main" {
  name = var.resource_group_name
}

data "azurerm_key_vault" "main" {
  name                = var.key_vault_name
  resource_group_name = var.resource_group_name
}

data "azurerm_servicebus_namespace" "main" {
  name                = var.service_bus_namespace
  resource_group_name = var.resource_group_name
}

# User-assigned managed identity
resource "azurerm_user_assigned_identity" "logic_app" {
  name                = "${var.logic_app_name}-identity"
  resource_group_name = var.resource_group_name
  location            = var.location
  tags                = var.tags
}

# Key Vault access policy for managed identity
resource "azurerm_key_vault_access_policy" "logic_app" {
  key_vault_id = data.azurerm_key_vault.main.id
  tenant_id    = data.azurerm_key_vault.main.tenant_id
  object_id    = azurerm_user_assigned_identity.logic_app.principal_id

  secret_permissions = [
    "Get",
    "List"
  ]
}

# Service Bus queues
resource "azurerm_servicebus_queue" "treasury_journals" {
  name         = "treasury-journals"
  namespace_id = data.azurerm_servicebus_namespace.main.id

  max_delivery_count                   = 10
  default_message_ttl                  = "P14D"
  lock_duration                        = "PT5M"
  enable_partitioning                  = false
  requires_duplicate_detection         = true
  duplicate_detection_history_time_window = "PT10M"
}

resource "azurerm_servicebus_queue" "treasury_settlement_tests" {
  name         = "treasury-settlement-tests"
  namespace_id = data.azurerm_servicebus_namespace.main.id

  max_delivery_count                   = 10
  default_message_ttl                  = "P14D"
  lock_duration                        = "PT5M"
  enable_partitioning                  = false
  requires_duplicate_detection         = true
  duplicate_detection_history_time_window = "PT10M"
}

resource "azurerm_servicebus_queue" "treasury_confirmations" {
  name         = "treasury-confirmations"
  namespace_id = data.azurerm_servicebus_namespace.main.id

  max_delivery_count                   = 10
  default_message_ttl                  = "P14D"
  lock_duration                        = "PT5M"
  enable_partitioning                  = false
  requires_duplicate_detection         = true
  duplicate_detection_history_time_window = "PT10M"
}

# Role assignment for Service Bus
resource "azurerm_role_assignment" "service_bus_sender" {
  scope                = data.azurerm_servicebus_namespace.main.id
  role_definition_name = "Azure Service Bus Data Sender"
  principal_id         = azurerm_user_assigned_identity.logic_app.principal_id
}

# Logic App workflow definition
locals {
  workflow_definition = {
    "$schema"        = "https://schema.management.azure.com/providers/Microsoft.Logic/schemas/2016-06-01/workflowdefinition.json#"
    contentVersion   = "1.0.0.0"
    parameters = {
      "$connections" = {
        defaultValue = {}
        type         = "Object"
      }
      lickValidationEndpoint = {
        defaultValue = var.lick_validation_endpoint
        type         = "String"
      }
      serviceBusNamespace = {
        defaultValue = var.service_bus_namespace
        type         = "String"
      }
      keyVaultName = {
        defaultValue = var.key_vault_name
        type         = "String"
      }
    }
    triggers = {
      manual = {
        type = "Request"
        kind = "Http"
        inputs = {
          method       = "POST"
          relativePath = "/treasury/genesis/enforce"
          schema = {
            type = "object"
            properties = {
              bank                           = { type = "string" }
              treasuryRef                    = { type = "string" }
              operatingRef                   = { type = "string" }
              settlementRef                  = { type = "string" }
              courtesyDepositRef             = { type = "string" }
              currency                       = { type = "string" }
              jurisdiction                   = { type = "string" }
              mode                           = { type = "string" }
              ledger_classification_confirmed = { type = "boolean" }
              callable                       = { type = "boolean" }
              internal_journal_enabled       = { type = "boolean" }
              ops_contact                    = { type = "string" }
              escalation_contact             = { type = "string" }
              testAmount                     = { type = "number" }
              signature                      = { type = "string" }
              timestamp                      = { type = "string" }
            }
            required = ["bank", "treasuryRef", "operatingRef", "settlementRef", "currency", "jurisdiction", "mode"]
          }
        }
      }
    }
    actions = {
      Initialize_Response = {
        type = "InitializeVariable"
        inputs = {
          variables = [
            {
              name  = "responseStatus"
              type  = "string"
              value = "PENDING"
            }
          ]
        }
        runAfter = {}
      }
      Initialize_ReasonCodes = {
        type = "InitializeVariable"
        inputs = {
          variables = [
            {
              name  = "reasonCodes"
              type  = "array"
              value = []
            }
          ]
        }
        runAfter = {
          Initialize_Response = ["Succeeded"]
        }
      }
      Initialize_RequiredBankActions = {
        type = "InitializeVariable"
        inputs = {
          variables = [
            {
              name  = "requiredBankActions"
              type  = "array"
              value = []
            }
          ]
        }
        runAfter = {
          Initialize_ReasonCodes = ["Succeeded"]
        }
      }
      Response = {
        type = "Response"
        kind = "Http"
        inputs = {
          statusCode = 200
          headers = {
            "Content-Type" = "application/json"
          }
          body = {
            status              = "@{variables('responseStatus')}"
            bank                = "@{triggerBody()?['bank']}"
            mode                = "@{triggerBody()?['mode']}"
            reasonCodes         = "@{variables('reasonCodes')}"
            requiredBankActions = "@{variables('requiredBankActions')}"
            timestamp           = "@{utcNow()}"
          }
        }
        runAfter = {
          Initialize_RequiredBankActions = ["Succeeded"]
        }
      }
    }
    outputs = {}
  }
}

# Logic App
resource "azurerm_logic_app_workflow" "treasury_genesis_enforcer" {
  name                = var.logic_app_name
  location            = var.location
  resource_group_name = var.resource_group_name
  tags                = var.tags

  identity {
    type         = "UserAssigned"
    identity_ids = [azurerm_user_assigned_identity.logic_app.id]
  }

  workflow_parameters = {
    "$connections" = jsonencode({
      defaultValue = {}
      type         = "Object"
    })
  }
}

# Outputs
output "logic_app_id" {
  description = "Logic App resource ID"
  value       = azurerm_logic_app_workflow.treasury_genesis_enforcer.id
}

output "logic_app_name" {
  description = "Logic App name"
  value       = azurerm_logic_app_workflow.treasury_genesis_enforcer.name
}

output "logic_app_access_endpoint" {
  description = "Logic App access endpoint"
  value       = azurerm_logic_app_workflow.treasury_genesis_enforcer.access_endpoint
}

output "managed_identity_id" {
  description = "Managed identity resource ID"
  value       = azurerm_user_assigned_identity.logic_app.id
}

output "managed_identity_principal_id" {
  description = "Managed identity principal ID"
  value       = azurerm_user_assigned_identity.logic_app.principal_id
}
