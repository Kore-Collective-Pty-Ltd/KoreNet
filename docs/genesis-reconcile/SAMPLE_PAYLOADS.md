# Sentinel Genesis Reconcile Trigger - Sample Payloads

## Overview

This document provides sample payloads for triggering the Genesis Reconcile system via both KRPT events and Logic App webhooks.

## KRPT Event Payloads

### Sample 1: DRY_RUN via KRPT Event

Use this payload to run a dry run reconciliation that generates a plan and report without executing any actions.

```json
{
  "triggerType": "KRPT.Sentinel.GenesisReconcile.v1",
  "triggerId": "KRPT-GR-20251229-001",
  "timestamp": "2025-12-29T10:00:00Z",
  "signerId": "sentinel-operator-001",
  "lickSignature": "",
  "callbackUrl": "",
  "request": {
    "environment": "uat",
    "targetScope": {
      "type": "ALL"
    },
    "timeWindow": {
      "start": "2025-12-22T00:00:00Z",
      "end": "2025-12-29T00:00:00Z"
    },
    "minAmount": 0,
    "currencyFilter": ["ZAR", "USD", "EUR"],
    "mode": "DRY_RUN",
    "requireHumanAck": false,
    "notifyOps": true,
    "opsDestinations": {
      "emails": ["acbops@korenet.cloud"],
      "teamsChannel": "https://outlook.office.com/webhook/korenet-ops",
      "webhookUrls": []
    },
    "maxBatchSize": 250,
    "correlationId": "CORR-GR-20251229-001"
  }
}
```

### Sample 2: EXECUTE via KRPT Event (Requires Human ACK)

Use this payload to run an execute reconciliation that requires human acknowledgment before processing.

```json
{
  "triggerType": "KRPT.Sentinel.GenesisReconcile.v1",
  "triggerId": "KRPT-GR-20251229-002",
  "timestamp": "2025-12-29T10:00:00Z",
  "signerId": "sentinel-operator-001",
  "lickSignature": "",
  "callbackUrl": "",
  "request": {
    "environment": "prod",
    "targetScope": {
      "type": "BANK",
      "bankCode": "ABSA"
    },
    "timeWindow": {
      "start": "2025-12-22T00:00:00Z",
      "end": "2025-12-29T00:00:00Z"
    },
    "minAmount": 1000,
    "currencyFilter": ["ZAR"],
    "mode": "EXECUTE",
    "requireHumanAck": true,
    "notifyOps": true,
    "opsDestinations": {
      "emails": ["acbops@korenet.cloud", "bryan@korenet.cloud"],
      "teamsChannel": "https://outlook.office.com/webhook/korenet-ops",
      "webhookUrls": ["https://api.korenet.cloud/ops/webhook"]
    },
    "maxBatchSize": 250,
    "correlationId": "CORR-GR-20251229-002"
  }
}
```

### Sample 3: EXECUTE with Range Scope

```json
{
  "triggerType": "KRPT.Sentinel.GenesisReconcile.v1",
  "triggerId": "KRPT-GR-20251229-003",
  "timestamp": "2025-12-29T10:00:00Z",
  "signerId": "sentinel-operator-001",
  "lickSignature": "",
  "callbackUrl": "",
  "request": {
    "environment": "prod",
    "targetScope": {
      "type": "RANGE",
      "rangeFrom": "TXN-2025-001",
      "rangeTo": "TXN-2025-999"
    },
    "timeWindow": null,
    "minAmount": 0,
    "currencyFilter": null,
    "mode": "EXECUTE",
    "requireHumanAck": true,
    "notifyOps": true,
    "opsDestinations": {
      "emails": ["acbops@korenet.cloud"],
      "teamsChannel": "",
      "webhookUrls": []
    },
    "maxBatchSize": 100,
    "correlationId": "CORR-GR-20251229-003"
  }
}
```

## Logic App Webhook Payloads

### Sample 4: DRY_RUN via Logic App Webhook

```json
{
  "webhookId": "LA-GR-20251229-001",
  "webhookSecret": "your-webhook-secret",
  "timestamp": "2025-12-29T10:00:00Z",
  "callbackUrl": "https://prod-00.westeurope.logic.azure.com/workflows/callback",
  "request": {
    "environment": "uat",
    "targetScope": {
      "type": "ALL"
    },
    "timeWindow": {
      "start": "2025-12-22T00:00:00Z",
      "end": "2025-12-29T00:00:00Z"
    },
    "minAmount": 0,
    "currencyFilter": ["ZAR", "USD", "EUR"],
    "mode": "DRY_RUN",
    "requireHumanAck": false,
    "notifyOps": true,
    "opsDestinations": {
      "emails": ["acbops@korenet.cloud"],
      "teamsChannel": "",
      "webhookUrls": []
    },
    "maxBatchSize": 250,
    "correlationId": "LA-CORR-20251229-001"
  }
}
```

### Sample 5: EXECUTE via Logic App Webhook

```json
{
  "webhookId": "LA-GR-20251229-002",
  "webhookSecret": "your-webhook-secret",
  "timestamp": "2025-12-29T10:00:00Z",
  "callbackUrl": "https://prod-00.westeurope.logic.azure.com/workflows/callback",
  "request": {
    "environment": "prod",
    "targetScope": {
      "type": "TAG",
      "tag": "high-priority"
    },
    "timeWindow": {
      "start": "2025-12-01T00:00:00Z",
      "end": "2025-12-29T00:00:00Z"
    },
    "minAmount": 10000,
    "currencyFilter": ["ZAR", "USD"],
    "mode": "EXECUTE",
    "requireHumanAck": true,
    "notifyOps": true,
    "opsDestinations": {
      "emails": ["acbops@korenet.cloud", "bryan@korenet.cloud"],
      "teamsChannel": "https://outlook.office.com/webhook/korenet-ops",
      "webhookUrls": ["https://api.korenet.cloud/ops/webhook"]
    },
    "maxBatchSize": 250,
    "correlationId": "LA-CORR-20251229-002"
  }
}
```

## Human ACK Response Payload

After receiving an ACK request, submit this payload to acknowledge and continue execution:

```json
{
  "runId": "GR-20251229100000-abc123def456",
  "ackPhrase": "ACK: RUN_GENESIS_RECONCILE GR-20251229100000-abc123def456",
  "acknowledgedBy": "bryan@korenet.cloud",
  "acknowledgedAt": "2025-12-29T10:30:00Z",
  "lickSignature": ""
}
```

## API Endpoints

### Webhook Endpoint

```
POST https://genesis-reconcile.korenet.cloud/api/genesis/reconcile/webhook
Content-Type: application/json
X-Webhook-Signature: sha256=<hmac-signature>

{webhook payload}
```

### ACK Submission Endpoint

```
POST https://genesis-reconcile.korenet.cloud/api/genesis/reconcile/ack
Content-Type: application/json

{ack response payload}
```

### Status Check Endpoint

```
GET https://genesis-reconcile.korenet.cloud/api/genesis/reconcile/status/{runId}
```

## cURL Examples

### Run DRY_RUN via Webhook

```bash
curl -X POST https://genesis-reconcile.korenet.cloud/api/genesis/reconcile/webhook \
  -H "Content-Type: application/json" \
  -H "X-Webhook-Signature: sha256=$(echo -n '{payload}' | openssl dgst -sha256 -hmac 'your-secret' | cut -d' ' -f2)" \
  -d '{
    "webhookId": "CLI-001",
    "webhookSecret": "your-webhook-secret",
    "timestamp": "2025-12-29T10:00:00Z",
    "request": {
      "environment": "uat",
      "targetScope": { "type": "ALL" },
      "mode": "DRY_RUN",
      "requireHumanAck": false,
      "notifyOps": false,
      "opsDestinations": { "emails": [], "teamsChannel": "", "webhookUrls": [] },
      "maxBatchSize": 250
    }
  }'
```

### Submit Human ACK

```bash
curl -X POST https://genesis-reconcile.korenet.cloud/api/genesis/reconcile/ack \
  -H "Content-Type: application/json" \
  -d '{
    "runId": "GR-20251229100000-abc123def456",
    "ackPhrase": "ACK: RUN_GENESIS_RECONCILE GR-20251229100000-abc123def456",
    "acknowledgedBy": "bryan@korenet.cloud"
  }'
```

### Check Run Status

```bash
curl -s https://genesis-reconcile.korenet.cloud/api/genesis/reconcile/status/GR-20251229100000-abc123def456 | jq
```

## Logic App Configuration

### HTTP Action Configuration

```json
{
  "type": "Http",
  "inputs": {
    "method": "POST",
    "uri": "https://genesis-reconcile.korenet.cloud/api/genesis/reconcile/webhook",
    "headers": {
      "Content-Type": "application/json",
      "X-Webhook-Signature": "@{concat('sha256=', base64(hmacSha256(body('Compose_Payload'), variables('WebhookSecret'))))}"
    },
    "body": "@body('Compose_Payload')"
  }
}
```

### Trigger Schema

```json
{
  "type": "object",
  "properties": {
    "webhookId": { "type": "string" },
    "webhookSecret": { "type": "string" },
    "timestamp": { "type": "string", "format": "date-time" },
    "callbackUrl": { "type": "string" },
    "request": {
      "type": "object",
      "properties": {
        "environment": { "type": "string", "enum": ["prod", "uat"] },
        "targetScope": {
          "type": "object",
          "properties": {
            "type": { "type": "string", "enum": ["ALL", "BANK", "RANGE", "TAG"] },
            "bankCode": { "type": "string" },
            "rangeFrom": { "type": "string" },
            "rangeTo": { "type": "string" },
            "tag": { "type": "string" }
          }
        },
        "timeWindow": {
          "type": "object",
          "properties": {
            "start": { "type": "string", "format": "date-time" },
            "end": { "type": "string", "format": "date-time" }
          }
        },
        "minAmount": { "type": "number" },
        "currencyFilter": { "type": "array", "items": { "type": "string" } },
        "mode": { "type": "string", "enum": ["DRY_RUN", "EXECUTE"] },
        "requireHumanAck": { "type": "boolean" },
        "notifyOps": { "type": "boolean" },
        "opsDestinations": {
          "type": "object",
          "properties": {
            "emails": { "type": "array", "items": { "type": "string" } },
            "teamsChannel": { "type": "string" },
            "webhookUrls": { "type": "array", "items": { "type": "string" } }
          }
        },
        "maxBatchSize": { "type": "integer" },
        "correlationId": { "type": "string" }
      }
    }
  }
}
```

## Response Examples

### Successful DRY_RUN Response

```json
{
  "success": true,
  "run_id": "GR-20251229100000-abc123def456",
  "phase": "DRY_RUN_REPORT",
  "mode": "DRY_RUN",
  "audit_path": "gbcc_audit/genesis_runs/GR-20251229100000-abc123def456/",
  "ack_required": false,
  "ack_request": null,
  "certificate": null
}
```

### EXECUTE Awaiting ACK Response

```json
{
  "success": true,
  "run_id": "GR-20251229100000-abc123def456",
  "phase": "HUMAN_ACK_GATE",
  "mode": "EXECUTE",
  "audit_path": "gbcc_audit/genesis_runs/GR-20251229100000-abc123def456/",
  "ack_required": true,
  "ack_request": {
    "required_phrase": "ACK: RUN_GENESIS_RECONCILE GR-20251229100000-abc123def456",
    "expires_at": "2025-12-30T10:00:00Z",
    "total_actions": 150,
    "completed_skipped": 50
  },
  "certificate": null
}
```

### Successful EXECUTE Response (After ACK)

```json
{
  "success": true,
  "run_id": "GR-20251229100000-abc123def456",
  "phase": "POST_RUN",
  "audit_path": "gbcc_audit/genesis_runs/GR-20251229100000-abc123def456/",
  "certificate": {
    "certificate_id": "CERT-GR-20251229100000-abc123def456",
    "totals": {
      "totalTransactions": 200,
      "successCount": 145,
      "failureCount": 5,
      "completedSkipped": 50,
      "dataRequiredSkipped": 0
    },
    "duration_seconds": 45.5
  }
}
```
