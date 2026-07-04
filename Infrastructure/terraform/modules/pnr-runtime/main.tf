# KoreNet PNR Runtime Event Backbone
# Provisions the Service Bus topics + subscriptions that carry the
# KORENET.ORCHESTRATION.EXECUTE event flow across the 8 layers and 4 agents:
#
#   INGRESS_NORMALIZATION  -> pnr.ingested
#   EVENTBUS_ROUTING       -> pnr.classified
#   CRM_STATE_ENFORCEMENT  -> pnr.ticket.created, pnr.assigned
#   (approval + execution)  -> pnr.approval.approved, pnr.executed, pnr.verified,
#                              pnr.audit.complete
#   (kill switch)           -> pnr.kill.armed
#   LIQUIDITY_ORACLE        -> liquidity.snapshot      (LiquidityOracleAgent)
#   CORRIDOR_ENGINE         -> corridor.scored         (CorridorAgent)
#   BANKING_SYNC            -> bank.transaction.visible
#   CHAIN_INDEXING          -> chain.tx.indexed        (ChainIndexAgent)
#
# Doctrine: all values parameterized; command/kill topics carry duplicate
# detection so a replayed CONFIRM/kill event cannot double-fire; every
# subscription dead-letters on expiry so nothing is silently dropped.

terraform {
  required_providers {
    azurerm = {
      source  = "hashicorp/azurerm"
      version = "~> 3.0"
    }
  }
}

# ---------------------------------------------------------------------------
# Variables
# ---------------------------------------------------------------------------

variable "resource_group_name" {
  description = "Resource group that owns the runtime Service Bus namespace"
  type        = string
  default     = "korenetprod"
}

variable "location" {
  description = "Azure region for the runtime namespace"
  type        = string
  default     = "southafricanorth"
}

variable "namespace_name" {
  description = "Name of the runtime Service Bus namespace"
  type        = string
  default     = "korenet-pnr-runtime"
}

variable "namespace_sku" {
  description = "Service Bus namespace SKU (Standard required for topics)"
  type        = string
  default     = "Standard"
}

variable "default_message_ttl" {
  description = "Default message time-to-live (ISO-8601 duration) for topics and subscriptions"
  type        = string
  default     = "P14D"
}

variable "max_delivery_count" {
  description = "Max delivery attempts before a message is dead-lettered"
  type        = number
  default     = 10
}

variable "lock_duration" {
  description = "Peek-lock duration for subscriptions (ISO-8601 duration)"
  type        = string
  default     = "PT5M"
}

variable "duplicate_detection_window" {
  description = "Duplicate-detection history window for command/kill topics (ISO-8601 duration)"
  type        = string
  default     = "PT10M"
}

variable "tags" {
  description = "Tags applied to all resources"
  type        = map(string)
  default = {
    Environment = "Production"
    Project     = "KoreNet"
    Component   = "PnrRuntime"
    ManagedBy   = "Terraform"
  }
}

# ---------------------------------------------------------------------------
# Topic definitions
#
# require_duplicate_detection is enabled on the topics whose replay would be
# unsafe: an approval/execution/verification/kill event must never be processed
# twice. Pure observability/telemetry topics keep it off to reduce cost.
# ---------------------------------------------------------------------------

locals {
  topics = {
    "pnr.ingested"             = { layer = "INGRESS_NORMALIZATION", dedup = false }
    "pnr.classified"           = { layer = "EVENTBUS_ROUTING", dedup = false }
    "pnr.ticket.created"       = { layer = "CRM_STATE_ENFORCEMENT", dedup = true }
    "pnr.assigned"             = { layer = "CRM_STATE_ENFORCEMENT", dedup = true }
    "pnr.approval.approved"    = { layer = "APPROVAL", dedup = true }
    "pnr.executed"             = { layer = "EXECUTION", dedup = true }
    "pnr.verified"             = { layer = "VERIFICATION", dedup = true }
    "pnr.audit.complete"       = { layer = "AUDIT", dedup = true }
    "pnr.kill.armed"           = { layer = "KILL_SWITCH", dedup = true }
    "liquidity.snapshot"       = { layer = "LIQUIDITY_ORACLE", dedup = false }
    "corridor.scored"          = { layer = "CORRIDOR_ENGINE", dedup = false }
    "bank.transaction.visible" = { layer = "BANKING_SYNC", dedup = false }
    "chain.tx.indexed"         = { layer = "CHAIN_INDEXING", dedup = false }
  }

  # topic -> list of subscription (consumer) names.
  subscriptions = {
    "pnr.ingested"             = ["ingress-normalizer"]
    "pnr.classified"           = ["eventbus-router"]
    "pnr.ticket.created"       = ["crm-state-enforcer"]
    "pnr.assigned"             = ["crm-state-enforcer", "agent-router"]
    "pnr.approval.approved"    = ["approval-orchestrator", "runbook-executor"]
    "pnr.executed"             = ["settlement-reconciliation", "audit-consumer"]
    "pnr.verified"             = ["audit-consumer"]
    "pnr.audit.complete"       = ["the-scribe"]
    "pnr.kill.armed"           = ["pnr-gate-consumer", "runbook-executor"]
    "liquidity.snapshot"       = ["liquidity-oracle-agent"]
    "corridor.scored"          = ["corridor-agent"]
    "bank.transaction.visible" = ["banking-sync"]
    "chain.tx.indexed"         = ["chain-index-agent"]
  }

  # Flatten topic -> [subs] into a single map keyed "topic|sub" for for_each.
  subscription_pairs = merge([
    for topic, subs in local.subscriptions : {
      for sub in subs : "${topic}|${sub}" => {
        topic = topic
        name  = sub
      }
    }
  ]...)
}

# ---------------------------------------------------------------------------
# Namespace
# ---------------------------------------------------------------------------

resource "azurerm_servicebus_namespace" "runtime" {
  name                = var.namespace_name
  location            = var.location
  resource_group_name = var.resource_group_name
  sku                 = var.namespace_sku
  tags                = var.tags
}

# ---------------------------------------------------------------------------
# Topics
# ---------------------------------------------------------------------------

resource "azurerm_servicebus_topic" "topics" {
  for_each = local.topics

  name         = each.key
  namespace_id = azurerm_servicebus_namespace.runtime.id

  default_message_ttl = var.default_message_ttl

  requires_duplicate_detection            = each.value.dedup
  duplicate_detection_history_time_window = each.value.dedup ? var.duplicate_detection_window : null
}

# ---------------------------------------------------------------------------
# Subscriptions (one per documented consumer; dead-letters on expiry)
# ---------------------------------------------------------------------------

resource "azurerm_servicebus_subscription" "subs" {
  for_each = local.subscription_pairs

  name                                 = each.value.name
  topic_id                             = azurerm_servicebus_topic.topics[each.value.topic].id
  max_delivery_count                   = var.max_delivery_count
  lock_duration                        = var.lock_duration
  default_message_ttl                  = var.default_message_ttl
  dead_lettering_on_message_expiration = true
}

# ---------------------------------------------------------------------------
# Outputs
# ---------------------------------------------------------------------------

output "namespace_id" {
  description = "Resource ID of the PNR runtime Service Bus namespace"
  value       = azurerm_servicebus_namespace.runtime.id
}

output "topic_ids" {
  description = "Map of topic name -> Service Bus topic resource ID"
  value       = { for name, t in azurerm_servicebus_topic.topics : name => t.id }
}

output "subscription_ids" {
  description = "Map of \"topic|subscription\" -> subscription resource ID"
  value       = { for key, s in azurerm_servicebus_subscription.subs : key => s.id }
}
