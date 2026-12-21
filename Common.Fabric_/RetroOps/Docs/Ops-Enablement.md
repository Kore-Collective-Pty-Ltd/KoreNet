# KoreNet Retro-Ops Enablement Guide

## Overview

This document provides the technical details for enabling and configuring the KoreNet Retro-Ops system in production environments. It covers infrastructure requirements, feature flags, rollout procedures, and operational considerations.

## Table of Contents

1. [Infrastructure Requirements](#infrastructure-requirements)
2. [Feature Flags](#feature-flags)
3. [Configuration Reference](#configuration-reference)
4. [Rollout Plan](#rollout-plan)
5. [Monitoring and Alerting](#monitoring-and-alerting)
6. [Troubleshooting](#troubleshooting)

---

## Infrastructure Requirements

### Required Components

#### 1. Idempotency Store (Required)

**Option A: Redis (Recommended for Production)**

```yaml
# Helm values
redis:
  enabled: true
  architecture: replication
  auth:
    enabled: true
    password: ${REDIS_PASSWORD}
  master:
    persistence:
      enabled: true
      size: 10Gi
  replica:
    replicaCount: 2
```

Connection string format:
```
redis-master.korenet.svc.cluster.local:6379,password=${REDIS_PASSWORD}
```

**Option B: Azure SQL**

```sql
-- Create idempotency tables
CREATE TABLE RetroOpsIdempotency (
    IdempotencyKey NVARCHAR(128) PRIMARY KEY,
    CompletionHash NVARCHAR(128),
    CompletedAt DATETIME2,
    CompletedBy NVARCHAR(256),
    CreatedAt DATETIME2 DEFAULT GETUTCDATE()
);

CREATE TABLE RetroOpsIdempotencyLocks (
    IdempotencyKey NVARCHAR(128) PRIMARY KEY,
    LockedAt DATETIME2,
    ExpiresAt DATETIME2,
    LockedBy NVARCHAR(256)
);

CREATE INDEX IX_RetroOpsIdempotencyLocks_ExpiresAt 
ON RetroOpsIdempotencyLocks(ExpiresAt);
```

#### 2. Dead Letter Queue (Required)

**Option A: Azure Service Bus (Recommended)**

```bash
# Create the DLQ queue
az servicebus queue create \
  --resource-group korenetprod \
  --namespace-name korenet-servicebus \
  --name ops-retro-dlq \
  --max-size 5120 \
  --default-message-time-to-live P14D
```

**Option B: File System**

```yaml
# Ensure persistent volume for DLQ
persistence:
  dlq:
    enabled: true
    storageClass: azure-file
    size: 50Gi
    mountPath: /var/korenet/retro-ops/exceptions
```

#### 3. Receipt Signing (Required for Production)

**Azure Key Vault Setup**

```bash
# Create signing key
az keyvault key create \
  --vault-name korenet-kv \
  --name retro-ops-signing-key \
  --kty RSA \
  --size 2048 \
  --ops sign verify

# Grant access to the service
az keyvault set-policy \
  --name korenet-kv \
  --spn ${SERVICE_PRINCIPAL_ID} \
  --key-permissions sign verify
```

#### 4. Observability (Recommended)

**Application Insights**

```yaml
# Helm values
applicationInsights:
  enabled: true
  connectionString: ${APPINSIGHTS_CONNECTION_STRING}
  samplingPercentage: 100
```

**OpenTelemetry Collector**

```yaml
opentelemetry:
  enabled: true
  endpoint: http://otel-collector.monitoring:4317
  serviceName: korenet-retro-ops
```

---

## Feature Flags

### Core Feature Flags

| Flag | Default | Description |
|------|---------|-------------|
| `RetroOps:Enabled` | `true` | Master enable/disable for retro-ops |
| `RetroOps:TwoPersonRule:Enabled` | `false` | Require two-person approval for GENESIS replays |
| `RetroOps:Watchdog:Enabled` | `true` | Enable background watchdog service |
| `RetroOps:FailFast` | `false` | Stop on first exception |

### Environment Variables

```bash
# Core settings
RETROOPS_ENABLED=true
RETROOPS_OUTPUT_DIRECTORY=/var/korenet/retro-ops/runs
RETROOPS_REPLAY_SAFE_WINDOW_DAYS=7

# Two-person rule
OPS_TWO_PERSON_RULE_ENABLED=false

# Watchdog
OPS_WATCHDOG_ENABLED=true
OPS_WATCHDOG_INTERVAL_MINUTES=10
OPS_WATCHDOG_AGE_THRESHOLD_MINUTES=15

# Throttling
OPS_THROTTLE_CORE_RPS=50
OPS_THROTTLE_TREASURY_RPS=10
OPS_THROTTLE_BANK_RPS=2

# Alerts
OPS_ALERT_EXCEPTION_RATE_THRESHOLD=0.1
```

---

## Configuration Reference

### Full appsettings.json Configuration

```json
{
  "RetroOps": {
    "Enabled": true,
    "OutputDirectory": "/var/korenet/retro-ops/runs",
    "ReplaySafeWindowDays": 7,
    "FailFast": false,
    
    "Redis": {
      "ConnectionString": "${REDIS_CONNECTION_STRING}",
      "KeyPrefix": "retro-ops:idemp"
    },
    
    "Sql": {
      "ConnectionString": "${RETROOPS_SQL_CONNECTION_STRING}"
    },
    
    "ServiceBus": {
      "ConnectionString": "${SERVICEBUS_CONNECTION_STRING}",
      "DlqQueueName": "ops-retro-dlq"
    },
    
    "DLQ": {
      "BasePath": "/var/korenet/retro-ops/exceptions"
    },
    
    "KeyVault": {
      "Url": "${KEYVAULT_URL}",
      "SigningKeyName": "retro-ops-signing-key"
    },
    
    "LocalCert": {
      "Path": "",
      "Password": ""
    },
    
    "TwoPersonRule": {
      "Enabled": false
    },
    
    "Resilience": {
      "MaxRetries": 1,
      "InitialBackoffMs": 1000,
      "MaxBackoffMs": 30000,
      "BackoffMultiplier": 2.0,
      "TimeoutMs": 30000,
      "CircuitBreakerFailureRatio": 0.5,
      "CircuitBreakerMinimumThroughput": 5,
      "CircuitBreakerSamplingDurationSeconds": 30,
      "CircuitBreakerBreakDurationSeconds": 60
    },
    
    "Throttle": {
      "CoreLedgerRps": 50,
      "CoreLedgerMaxConcurrency": 20,
      "TreasuryMirrorRps": 10,
      "TreasuryMirrorMaxConcurrency": 5,
      "BankFacingIndexRps": 2,
      "BankFacingIndexMaxConcurrency": 2
    },
    
    "Watchdog": {
      "Enabled": true,
      "IntervalMinutes": 10,
      "AgeThresholdMinutes": 15,
      "MaxAttemptsPerDay": 3
    },
    
    "Alerts": {
      "ExceptionRateThreshold": 0.1,
      "AppInsightsEnabled": true,
      "TeamsEnabled": false,
      "TeamsWebhookUrl": "${TEAMS_WEBHOOK_URL}"
    }
  }
}
```

### Helm Values Override

```yaml
# values-retro-ops.yaml
retroOps:
  enabled: true
  
  idempotency:
    backend: redis  # or "sql"
    redis:
      connectionString: "redis-master.korenet.svc.cluster.local:6379"
      keyPrefix: "retro-ops:idemp"
    sql:
      connectionString: ""
  
  dlq:
    backend: servicebus  # or "filesystem"
    servicebus:
      connectionString: ""
      queueName: "ops-retro-dlq"
    filesystem:
      basePath: "/var/korenet/retro-ops/exceptions"
  
  signing:
    backend: keyvault  # or "localcert"
    keyvault:
      url: "https://korenet-kv.vault.azure.net"
      keyName: "retro-ops-signing-key"
    localcert:
      path: ""
      password: ""
  
  twoPersonRule:
    enabled: false
  
  watchdog:
    enabled: true
    intervalMinutes: 10
    ageThresholdMinutes: 15
    maxAttemptsPerDay: 3
  
  throttle:
    coreLedger:
      rps: 50
      maxConcurrency: 20
    treasuryMirror:
      rps: 10
      maxConcurrency: 5
    bankFacingIndex:
      rps: 2
      maxConcurrency: 2
  
  alerts:
    exceptionRateThreshold: 0.1
    appInsights:
      enabled: true
    teams:
      enabled: false
      webhookUrl: ""
```

---

## Rollout Plan

### Phase 1: Staging Environment (Week 1)

1. **Deploy infrastructure**
   - Redis cluster
   - Service Bus queue
   - Key Vault key

2. **Enable with conservative settings**
   ```yaml
   retroOps:
     enabled: true
     watchdog:
       enabled: false  # Disable initially
     throttle:
       coreLedger:
         rps: 10  # Start low
   ```

3. **Run smoke tests**
   ```bash
   retro-ops-runall --env staging --from "$(date -d '1 day ago' +%Y-%m-%d)" --to "$(date +%Y-%m-%d)"
   ```

4. **Verify artifacts**
   - Check all folders are created
   - Verify hashes are deterministic
   - Confirm signature is valid

### Phase 2: Production Canary (Week 2)

1. **Enable for subset of transactions**
   - Configure to process only specific transaction types
   - Monitor exception rates

2. **Enable watchdog**
   ```yaml
   watchdog:
     enabled: true
     intervalMinutes: 30  # Start with longer interval
   ```

3. **Monitor metrics**
   - Exception rate < 5%
   - Circuit breakers stable
   - No performance degradation

### Phase 3: Full Production (Week 3+)

1. **Increase throttle limits**
   ```yaml
   throttle:
     coreLedger:
       rps: 50
     treasuryMirror:
       rps: 10
     bankFacingIndex:
       rps: 2
   ```

2. **Enable two-person rule (if required)**
   ```yaml
   twoPersonRule:
     enabled: true
   ```

3. **Reduce watchdog interval**
   ```yaml
   watchdog:
     intervalMinutes: 10
   ```

---

## Monitoring and Alerting

### Key Metrics

| Metric | Description | Alert Threshold |
|--------|-------------|-----------------|
| `retro_ops_scanned_total` | Total transactions scanned | - |
| `retro_ops_reconciled_total` | Successfully reconciled | - |
| `retro_ops_exceptions_total` | Failed transactions | > 10% of qualified |
| `retro_ops_latency_ms` | Processing latency | p99 > 5000ms |
| `retro_ops_circuit_breaker_open` | Circuit breaker state | Any open |

### Prometheus Queries

```promql
# Exception rate
sum(rate(retro_ops_exceptions_total[5m])) / sum(rate(retro_ops_qualified_total[5m]))

# Average latency by stage
histogram_quantile(0.99, sum(rate(retro_ops_latency_ms_bucket[5m])) by (stage, le))

# Circuit breaker status
retro_ops_circuit_breaker_open{connector_type="CoreLedger"}
```

### Alert Rules

```yaml
groups:
  - name: retro-ops
    rules:
      - alert: RetroOpsHighExceptionRate
        expr: |
          sum(rate(retro_ops_exceptions_total[5m])) / 
          sum(rate(retro_ops_qualified_total[5m])) > 0.1
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "High exception rate in retro-ops"
          
      - alert: RetroOpsCircuitBreakerOpen
        expr: retro_ops_circuit_breaker_open == 1
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Circuit breaker open for {{ $labels.connector_type }}"
          
      - alert: RetroOpsWatchdogFailures
        expr: increase(retro_ops_watchdog_failures_total[1h]) > 10
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Watchdog detecting persistent failures"
```

---

## Troubleshooting

### Common Issues

#### 1. Idempotency Store Connection Failed

**Symptoms**: Run fails immediately with connection error

**Resolution**:
```bash
# Check Redis connectivity
redis-cli -h redis-master.korenet.svc.cluster.local ping

# Check SQL connectivity
sqlcmd -S ${SQL_SERVER} -d ${SQL_DATABASE} -Q "SELECT 1"
```

#### 2. Circuit Breaker Keeps Opening

**Symptoms**: Transactions failing with CONNECTOR_DEGRADED

**Resolution**:
1. Check downstream connector health
2. Review error logs for root cause
3. Temporarily increase failure threshold:
   ```json
   "CircuitBreakerFailureRatio": 0.7
   ```

#### 3. Signature Verification Fails

**Symptoms**: Banks report invalid signature

**Resolution**:
1. Verify Key Vault key is accessible
2. Check key hasn't been rotated
3. Ensure correct algorithm (RS256)

#### 4. Watchdog Not Running

**Symptoms**: Stuck transactions not being processed

**Resolution**:
```bash
# Check watchdog status
kubectl logs -l app=korenet-api | grep -i watchdog

# Verify configuration
kubectl get configmap korenet-config -o yaml | grep -A 10 Watchdog
```

#### 5. High Latency

**Symptoms**: Runs taking too long

**Resolution**:
1. Check throttle settings aren't too restrictive
2. Review connector response times
3. Consider increasing concurrency limits

### Support Escalation

1. **Level 1**: Check logs and metrics
2. **Level 2**: Review configuration and infrastructure
3. **Level 3**: Contact engineering team

---

## Appendix: IaC Snippets

### Terraform: Service Bus Queue

```hcl
resource "azurerm_servicebus_queue" "retro_ops_dlq" {
  name         = "ops-retro-dlq"
  namespace_id = azurerm_servicebus_namespace.korenet.id

  max_size_in_megabytes                = 5120
  default_message_ttl                  = "P14D"
  dead_lettering_on_message_expiration = true
  max_delivery_count                   = 10
}
```

### Terraform: Key Vault Key

```hcl
resource "azurerm_key_vault_key" "retro_ops_signing" {
  name         = "retro-ops-signing-key"
  key_vault_id = azurerm_key_vault.korenet.id
  key_type     = "RSA"
  key_size     = 2048

  key_opts = [
    "sign",
    "verify",
  ]
}
```

### Bicep: Redis Cache

```bicep
resource redisCache 'Microsoft.Cache/redis@2023-08-01' = {
  name: 'korenet-redis'
  location: location
  properties: {
    sku: {
      name: 'Standard'
      family: 'C'
      capacity: 2
    }
    enableNonSslPort: false
    minimumTlsVersion: '1.2'
  }
}
```

---

*Document Version: 1.0.0*
*Last Updated: 2025-12-21*
