# ---------------------------------------------------------------------------
# KoreNet Runtime orchestration event topics.
#
# Part of the `infra/terraform` root module. Reuses the `azurerm` provider +
# remote backend from main.tf and the `korenet-runtime` Premium namespace
# declared in runtime-servicebus.tf (azurerm_servicebus_namespace.runtime).
#
# These are the 13 topics of KORENET.ORCHESTRATION.EXECUTE, mapping 1:1 to the
# 8 layers + 4 agents:
#   INGRESS_NORMALIZATION  -> pnr.ingested
#   EVENTBUS_ROUTING       -> pnr.classified
#   CRM_STATE_ENFORCEMENT  -> pnr.ticket.created, pnr.assigned
#   (approval/execution)    -> pnr.approval.approved, pnr.executed, pnr.verified,
#                              pnr.audit.complete
#   (kill switch)           -> pnr.kill.armed
#   LIQUIDITY_ORACLE        -> liquidity.snapshot       (LiquidityOracleAgent)
#   CORRIDOR_ENGINE         -> corridor.scored          (CorridorAgent)
#   BANKING_SYNC            -> bank.transaction.visible
#   CHAIN_INDEXING          -> chain.tx.indexed         (ChainIndexAgent)
#
# Hardening over the bare snippet: duplicate detection on the command/kill
# topics so a replayed CONFIRM or kill event cannot double-fire; one
# dead-lettering subscription per documented consumer (AGENTS.md) so nothing is
# silently dropped. apply is gated — run `terraform plan` and review first.
# ---------------------------------------------------------------------------

locals {
  # topic name -> require duplicate detection? (true for command/kill topics
  # whose replay would be unsafe; false for pure telemetry).
  orchestration_topics = {
    "pnr.ingested"             = false
    "pnr.classified"           = false
    "pnr.ticket.created"       = true
    "pnr.assigned"             = true
    "pnr.approval.approved"    = true
    "pnr.executed"             = true
    "pnr.verified"             = true
    "pnr.audit.complete"       = true
    "pnr.kill.armed"           = true
    "liquidity.snapshot"       = false
    "corridor.scored"          = false
    "bank.transaction.visible" = false
    "chain.tx.indexed"         = false
  }

  # topic -> documented consumer subscription names (AGENTS.md).
  orchestration_subscriptions = {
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
  orchestration_subscription_pairs = merge([
    for topic, subs in local.orchestration_subscriptions : {
      for sub in subs : "${topic}|${sub}" => {
        topic = topic
        name  = sub
      }
    }
  ]...)
}

resource "azurerm_servicebus_topic" "orchestration" {
  for_each = local.orchestration_topics

  name         = each.key
  namespace_id = azurerm_servicebus_namespace.runtime.id

  default_message_ttl = "P14D"
  support_ordering    = true

  requires_duplicate_detection            = each.value
  duplicate_detection_history_time_window = each.value ? "PT10M" : null
}

resource "azurerm_servicebus_subscription" "orchestration" {
  for_each = local.orchestration_subscription_pairs

  name                                 = each.value.name
  topic_id                             = azurerm_servicebus_topic.orchestration[each.value.topic].id
  max_delivery_count                   = 10
  lock_duration                        = "PT30S"
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
}

output "korenet_runtime_orchestration_topic_ids" {
  description = "Map of orchestration topic name -> Service Bus topic resource ID."
  value       = { for name, t in azurerm_servicebus_topic.orchestration : name => t.id }
}
