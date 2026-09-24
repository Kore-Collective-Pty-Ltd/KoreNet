#!/usr/bin/env pwsh
<#
.SYNOPSIS
  Patches all MCP deployments in korenet-copilot with full Service Bus,
  EventHub, and Graph wiring. Idempotent — safe to re-run.

  Usage: ./patch-mcp-deployments.ps1
#>

$ns = "korenet-copilot"

# ── Helper: patch a deployment with strategic merge ──────────────────────────
function Apply-DeployPatch {
  param([string]$name, [string]$patch)
  $r = kubectl patch deploy $name -n $ns --type=strategic -p $patch 2>&1
  Write-Host "  ${name}: $r"
}

# ── Common patch: add mcp-bus-secrets + mcp-eventhub-config to all deploys ──
# The configMapRef to mcp-eventhub-config gives all EH topic names
# The secretRef to mcp-bus-secrets gives SB + EH connection strings
$commonEnvFromPatch = @'
{"spec":{"template":{"spec":{"containers":[{"name":"CNAME","envFrom":[
  {"configMapRef":{"name":"mcp-common-config"}},
  {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
  {"configMapRef":{"name":"mcp-graph-config","optional":true}},
  {"secretRef":{"name":"mcp-bus-secrets","optional":false}}
]}]}}}}
'@

Write-Host "=== Patching MCP deployments with SB+EH+Graph wiring ==="

# ── mcp-korenet ───────────────────────────────────────────────────────────────
Write-Host "`n[mcp-korenet]"
$p = $commonEnvFromPatch -replace "CNAME","mcp-korenet"
Patch-Deploy "mcp-korenet" ($p | ConvertTo-Json -Depth 10 -Compress)
# Additional: direct SB topic env vars
kubectl patch deploy mcp-korenet -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-korenet","env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-korenet"},
    {"name":"EH_HUBS","value":"korenet-canonical-events,control-plane-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-korenet"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-settlement ────────────────────────────────────────────────────────────
Write-Host "`n[mcp-settlement]"
kubectl patch deploy mcp-settlement -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-settlement","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-settlement"},
    {"name":"EH_HUBS","value":"settlement-events,compliance-events,korenet-canonical-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-settlement"},
    {"name":"SB_TOPIC_SUBSCRIBE","value":"korenet-settlement-events,korenet-payment-events,korenet-compliance-events"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-payments ──────────────────────────────────────────────────────────────
Write-Host "`n[mcp-payments]"
kubectl patch deploy mcp-payments -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-payments","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-payments"},
    {"name":"EH_HUBS","value":"settlement-events,compliance-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-payments"},
    {"name":"SB_TOPIC_SUBSCRIBE","value":"korenet-payment-events,korenet-settlement-events,korenet-compliance-events"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-atomic-settlement ─────────────────────────────────────────────────────
Write-Host "`n[mcp-atomic-settlement]"
kubectl patch deploy mcp-atomic-settlement -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-atomic-settlement","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-atomic-settlement"},
    {"name":"EH_HUBS","value":"settlement-events,korenet-canonical-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-atomic-settlement"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-escrow-smart-contracts ────────────────────────────────────────────────
Write-Host "`n[mcp-escrow-smart-contracts]"
kubectl patch deploy mcp-escrow-smart-contracts -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-escrow-smart-contracts","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-escrow-smart-contracts"},
    {"name":"EH_HUBS","value":"settlement-events,korenet-canonical-events,compliance-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-escrow-smart-contracts"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-graph ─────────────────────────────────────────────────────────────────
Write-Host "`n[mcp-graph]"
kubectl patch deploy mcp-graph -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-graph","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"configMapRef":{"name":"mcp-graph-config","optional":true}},
    {"secretRef":{"name":"mcp-graph-secrets"}},
    {"secretRef":{"name":"teams-secrets","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-graph"},
    {"name":"EH_HUBS","value":"control-plane-events,escalation-events,persona-events,agent-fleet-events"},
    {"name":"SB_TOPIC_INBOUND","value":"korenet-graph-events"},
    {"name":"SB_TOPIC_OUTBOUND","value":"korenet-teams-events"},
    {"name":"SB_SUBSCRIPTION_INBOUND","value":"mcp-graph-inbound"},
    {"name":"SB_SUBSCRIPTION_SENTINEL","value":"mcp-graph-sentinel"},
    {"name":"SB_SUBSCRIPTION_AGENTS","value":"mcp-graph-agents"},
    {"name":"GRAPH_INBOUND_SB_TOPIC","value":"korenet-graph-events"},
    {"name":"GRAPH_OUTBOUND_SB_TOPIC","value":"korenet-teams-events"},
    {"name":"GRAPH_BIDIRECTIONAL","value":"true"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-eventbus ──────────────────────────────────────────────────────────────
Write-Host "`n[mcp-eventbus]"
kubectl patch deploy mcp-eventbus -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-eventbus","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"teams-secrets","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-eventbus"},
    {"name":"EH_HUBS","value":"agent-fleet-events,control-plane-events,sentinel-events"},
    {"name":"SB_TOPICS_PUBLISH","value":"korenet-agent-events,korenet-fleet-events,korenet-teams-events,korenet-mcp-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-eventbus"},
    {"name":"EVENTBUS_FULL_WIREUP","value":"true"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-koreoracle ────────────────────────────────────────────────────────────
Write-Host "`n[mcp-koreoracle]"
kubectl patch deploy mcp-koreoracle -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-koreoracle","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-koreoracle"},
    {"name":"EH_HUBS","value":"korenet-canonical-events,gbcc-events,settlement-events"},
    {"name":"SB_TOPICS_PUBLISH","value":"korenet-oracle-events,korenet-bridge-events,korenet-chain-events,korenet-validator-events,korenet-gbcc-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-koreoracle"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-control-plane ─────────────────────────────────────────────────────────
Write-Host "`n[mcp-control-plane]"
kubectl patch deploy mcp-control-plane -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-control-plane","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-control-plane"},
    {"name":"EH_HUBS","value":"control-plane-events,agent-fleet-events,sentinel-events,escalation-events"},
    {"name":"SB_TOPICS_SUBSCRIBE","value":"sentinel-events,korenet-control-plane-events,korenet-pnr-events,korenet-fleet-events,korenet-agent-events,korenet-mcp-events"},
    {"name":"SB_TOPICS_PUBLISH","value":"korenet-control-plane-events,korenet-audit-events,korenet-infrastructure-errors"},
    {"name":"SB_SUBSCRIPTION","value":"control-plane"},
    {"name":"CONTROL_PLANE_FULL_WIREUP","value":"true"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-ull ───────────────────────────────────────────────────────────────────
Write-Host "`n[mcp-ull]"
kubectl patch deploy mcp-ull -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-ull","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-ull"},
    {"name":"EH_HUBS","value":"settlement-events,korenet-canonical-events,gbcc-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-ull"},
    {"name":"SB_TOPIC_SUBSCRIBE","value":"korenet-settlement-events,korenet-sovereign-events,korenet-universal-events"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-github ────────────────────────────────────────────────────────────────
Write-Host "`n[mcp-github]"
kubectl patch deploy mcp-github -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-github","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-github-secrets"}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-github"},
    {"name":"EH_HUBS","value":"agent-fleet-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-github"},
    {"name":"SB_TOPIC_PUBLISH","value":"korenet-github-events"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

# ── mcp-runbook-executor ──────────────────────────────────────────────────────
Write-Host "`n[mcp-runbook-executor]"
kubectl patch deploy mcp-runbook-executor -n $ns --type=strategic -p '{
  "spec":{"template":{"spec":{"containers":[{"name":"mcp-runbook-executor","envFrom":[
    {"configMapRef":{"name":"mcp-common-config"}},
    {"configMapRef":{"name":"mcp-eventhub-config","optional":true}},
    {"secretRef":{"name":"mcp-bus-secrets"}}
  ],"env":[
    {"name":"SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"AZURE_SERVICEBUS_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"BOND_SERVICEBUS_CONNECTION_STRING"}}},
    {"name":"EVENTHUB_CONNECTION_STRING","valueFrom":{"secretKeyRef":{"name":"mcp-bus-secrets","key":"EVENTHUB_CONNECTION_STRING"}}},
    {"name":"EH_CONSUMER_GROUP","value":"mcp-runbook-executor"},
    {"name":"EH_HUBS","value":"control-plane-events,escalation-events"},
    {"name":"SB_SUBSCRIPTION","value":"mcp-runbook-executor"},
    {"name":"SB_TOPICS_SUBSCRIBE","value":"korenet-control-plane-events,korenet-audit-events,korenet-pnr-events"},
    {"name":"SB_TOPIC_PUBLISH","value":"korenet-infrastructure-errors"}
  ]}]}}}}' 2>&1 | Select-Object -Last 1

Write-Host "`n=== All MCP deployments patched ==="
kubectl get deploy -n korenet-copilot --no-headers 2>&1
