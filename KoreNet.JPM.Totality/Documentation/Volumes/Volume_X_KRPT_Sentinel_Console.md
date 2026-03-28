# JPM TOTALITY CODEX
## Volume X: KRPT + Sentinel Console

**Version:** 77777.7.7  
**Classification:** SOVEREIGN CONFIDENTIAL  
**Issuing Authority:** Kore Collective Pty Ltd (2020/118214/07)  
**Effective Date:** December 2025

---

## Executive Summary

The KRPT + Sentinel Console volume documents the Kore Real-time Payment Terminal (KRPT) and Sentinel monitoring console that provide operational control and visibility for the JPM Totality system. This volume covers the KRPT interface, Sentinel monitoring capabilities, alerting systems, and operational procedures.

---

## 1. KRPT Overview

### 1.1 System Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                    KORE REAL-TIME PAYMENT TERMINAL (KRPT)                │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    COMMAND INTERFACE                              │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │  Payment    │  │   Vault     │  │  Compliance │              │   │
│  │  │  Commands   │  │  Commands   │  │  Commands   │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    REAL-TIME DISPLAY                              │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │ Transaction │  │   System    │  │   Alert     │              │   │
│  │  │   Stream    │  │   Status    │  │   Feed      │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    CONTROL PANEL                                  │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │   System    │  │  Emergency  │  │   Config    │              │   │
│  │  │  Controls   │  │  Overrides  │  │  Management │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 1.2 KRPT Features

| Feature | Description | Access Level |
|---------|-------------|--------------|
| Transaction Stream | Real-time transaction feed | SILVER+ |
| Payment Initiation | Create new payments | GOLD+ |
| Vault Management | Manage vault operations | GOLD+ |
| System Controls | Start/stop services | PLATINUM+ |
| Emergency Override | UV-LICK activation | SOVEREIGN |

### 1.3 KRPT Interface

#### 1.3.1 Main Dashboard

```
┌─────────────────────────────────────────────────────────────────────────┐
│  KRPT v77777.7.7                              [GOLD] operator@korenet  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  TRANSACTION STREAM                                                      │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │ 00:00:01 │ TXN-001 │ SWIFT  │ $1,000,000 │ PROCESSING │ ████░░ │    │
│  │ 00:00:02 │ TXN-002 │ FEDWIRE│ $500,000   │ SETTLED    │ ██████ │    │
│  │ 00:00:03 │ TXN-003 │ ACH    │ $50,000    │ PENDING    │ ██░░░░ │    │
│  │ 00:00:04 │ TXN-004 │ RTP    │ $10,000    │ COMPLETED  │ ██████ │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│  SYSTEM STATUS                           ALERTS                          │
│  ┌─────────────────────────┐            ┌─────────────────────────┐     │
│  │ Gateway    │ ● HEALTHY │            │ [!] 3 Compliance alerts │     │
│  │ Ledger     │ ● HEALTHY │            │ [i] 2 System notices    │     │
│  │ Compliance │ ● HEALTHY │            │                         │     │
│  │ Callback   │ ● HEALTHY │            │                         │     │
│  └─────────────────────────┘            └─────────────────────────┘     │
│                                                                          │
│  COMMANDS: [P]ayment [V]ault [C]ompliance [S]ystem [H]elp [Q]uit        │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 1.3.2 Command Reference

| Command | Description | Syntax |
|---------|-------------|--------|
| payment new | Create payment | `payment new --rail SWIFT --amount 1000000` |
| payment status | Check status | `payment status TXN-001` |
| payment cancel | Cancel payment | `payment cancel TXN-001 --reason "User request"` |
| vault balance | Check balance | `vault balance VLT-001` |
| vault transfer | Internal transfer | `vault transfer --from VLT-001 --to VLT-002 --amount 50000` |
| compliance screen | Screen entity | `compliance screen "Entity Name"` |
| system status | System health | `system status` |
| system restart | Restart service | `system restart gateway` |

---

## 2. Sentinel Console

### 2.1 Sentinel Architecture

```
┌─────────────────────────────────────────────────────────────────────────┐
│                        SENTINEL CONSOLE                                  │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    MONITORING LAYER                               │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │   Metrics   │  │    Logs     │  │   Traces    │              │   │
│  │  │  Collector  │  │  Aggregator │  │  Collector  │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    ANALYSIS LAYER                                 │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │   Anomaly   │  │   Pattern   │  │  Predictive │              │   │
│  │  │  Detection  │  │  Analysis   │  │  Analytics  │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
│  ┌──────────────────────────────────────────────────────────────────┐   │
│  │                    ALERTING LAYER                                 │   │
│  │  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐              │   │
│  │  │   Alert     │  │   Alert     │  │   Alert     │              │   │
│  │  │   Rules     │  │   Router    │  │   Actions   │              │   │
│  │  └─────────────┘  └─────────────┘  └─────────────┘              │   │
│  └──────────────────────────────────────────────────────────────────┘   │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

### 2.2 Monitoring Capabilities

#### 2.2.1 Metrics Collection

| Metric Category | Metrics | Collection Interval |
|-----------------|---------|---------------------|
| Transaction | Volume, latency, success rate | 10 seconds |
| System | CPU, memory, disk, network | 30 seconds |
| Application | Request rate, error rate, queue depth | 10 seconds |
| Business | Settlement rate, compliance rate | 1 minute |

#### 2.2.2 Log Aggregation

```json
{
  "log_sources": [
    {
      "source": "kore-jpm-gateway-v2",
      "type": "APPLICATION",
      "format": "JSON",
      "retention": "30d"
    },
    {
      "source": "kore-jpm-ledger-oracle",
      "type": "APPLICATION",
      "format": "JSON",
      "retention": "30d"
    },
    {
      "source": "kubernetes",
      "type": "INFRASTRUCTURE",
      "format": "JSON",
      "retention": "7d"
    }
  ]
}
```

#### 2.2.3 Distributed Tracing

```json
{
  "trace_config": {
    "sampling_rate": 0.1,
    "trace_id_header": "X-Trace-ID",
    "span_id_header": "X-Span-ID",
    "propagation": "W3C",
    "exporters": [
      {
        "type": "JAEGER",
        "endpoint": "http://jaeger.korenet.svc:14268/api/traces"
      },
      {
        "type": "ZIPKIN",
        "endpoint": "http://zipkin.korenet.svc:9411/api/v2/spans"
      }
    ]
  }
}
```

### 2.3 Sentinel Dashboard

#### 2.3.1 Overview Panel

```
┌─────────────────────────────────────────────────────────────────────────┐
│  SENTINEL CONSOLE v77777.7.7                                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  SYSTEM HEALTH                                                           │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                                                                  │    │
│  │  Gateway    ████████████████████ 100%  ● Healthy                │    │
│  │  Ledger     ████████████████████ 100%  ● Healthy                │    │
│  │  Visibility ████████████████████ 100%  ● Healthy                │    │
│  │  Liquidity  ████████████████████ 100%  ● Healthy                │    │
│  │  Simulator  ████████████████████ 100%  ● Healthy                │    │
│  │  Regulator  ████████████████████ 100%  ● Healthy                │    │
│  │  Callback   ████████████████████ 100%  ● Healthy                │    │
│  │                                                                  │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
│  TRANSACTION METRICS (Last 1 Hour)                                       │
│  ┌─────────────────────────────────────────────────────────────────┐    │
│  │                                                                  │    │
│  │  Volume:     12,500 transactions                                │    │
│  │  Success:    99.95%                                             │    │
│  │  Latency:    p50: 45ms  p95: 180ms  p99: 420ms                 │    │
│  │  Throughput: 3.5 TPS                                            │    │
│  │                                                                  │    │
│  └─────────────────────────────────────────────────────────────────┘    │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

#### 2.3.2 Alert Panel

```
┌─────────────────────────────────────────────────────────────────────────┐
│  ACTIVE ALERTS                                                           │
├─────────────────────────────────────────────────────────────────────────┤
│                                                                          │
│  [CRITICAL] 00:00:01 - High error rate on Gateway (5.2%)                │
│             Service: kore-jpm-gateway-v2                                 │
│             Action: Investigating                                        │
│                                                                          │
│  [WARNING]  00:00:05 - Elevated latency on Ledger Oracle                │
│             Service: kore-jpm-ledger-oracle                              │
│             p99 Latency: 850ms (threshold: 500ms)                        │
│                                                                          │
│  [INFO]     00:00:10 - Scheduled maintenance window approaching         │
│             Window: 2025-12-04 02:00-04:00 UTC                           │
│                                                                          │
└─────────────────────────────────────────────────────────────────────────┘
```

---

## 3. Alerting System

### 3.1 Alert Rules

#### 3.1.1 Rule Definition

```yaml
alert_rules:
  - name: HighErrorRate
    condition: |
      sum(rate(http_requests_total{status=~"5.."}[5m])) 
      / sum(rate(http_requests_total[5m])) > 0.05
    for: 5m
    severity: critical
    annotations:
      summary: "High error rate detected on {{ $labels.service }}"
      description: "Error rate is {{ $value | humanizePercentage }}"
    actions:
      - type: PAGERDUTY
        service_key: "{{ secrets.PAGERDUTY_KEY }}"
      - type: TEAMS
        channel: "#jpm-totality-alerts"

  - name: HighLatency
    condition: |
      histogram_quantile(0.99, 
        sum(rate(http_request_duration_seconds_bucket[5m])) by (le, service)
      ) > 1
    for: 5m
    severity: warning
    annotations:
      summary: "High latency detected on {{ $labels.service }}"
      description: "p99 latency is {{ $value | humanizeDuration }}"
    actions:
      - type: TEAMS
        channel: "#jpm-totality-alerts"

  - name: PodNotReady
    condition: |
      kube_pod_status_ready{namespace="korenet", pod=~"kore-jpm-.*"} == 0
    for: 5m
    severity: critical
    annotations:
      summary: "Pod {{ $labels.pod }} is not ready"
    actions:
      - type: PAGERDUTY
        service_key: "{{ secrets.PAGERDUTY_KEY }}"
```

### 3.2 Alert Routing

```yaml
alert_routing:
  default_receiver: teams-jpm-totality
  routes:
    - match:
        severity: critical
      receiver: pagerduty-critical
      continue: true
    - match:
        severity: critical
      receiver: teams-jpm-totality-critical
    - match:
        severity: warning
      receiver: teams-jpm-totality
    - match:
        alertname: ComplianceAlert
      receiver: compliance-team

receivers:
  - name: pagerduty-critical
    pagerduty_configs:
      - service_key: "{{ secrets.PAGERDUTY_KEY }}"
        severity: critical
  
  - name: teams-jpm-totality
    teams_configs:
      - channel: "#jpm-totality-alerts"
        send_resolved: true
  
  - name: teams-jpm-totality-critical
    teams_configs:
      - channel: "#jpm-totality-critical"
        send_resolved: true
  
  - name: compliance-team
    email_configs:
      - to: "compliance@korenet.cloud"
        send_resolved: true
```

### 3.3 Alert Actions

| Action Type | Description | Configuration |
|-------------|-------------|---------------|
| PAGERDUTY | Create incident | Service key, severity |
| TEAMS | Send message | Channel, template |
| EMAIL | Send email | Recipients, template |
| WEBHOOK | HTTP callback | URL, headers, body |
| SMS | Send SMS | Phone numbers |
| RUNBOOK | Execute runbook | Runbook ID |

---

## 4. Operational Procedures

### 4.1 Daily Operations

#### 4.1.1 Morning Checklist

```
□ Review overnight alerts
□ Check system health dashboard
□ Verify all services healthy
□ Review pending compliance cases
□ Check settlement status
□ Review error rates
□ Verify backup completion
```

#### 4.1.2 Shift Handover

```json
POST /api/v1/sentinel/handover
{
  "outgoing_operator": "operator1@korenet.cloud",
  "incoming_operator": "operator2@korenet.cloud",
  "timestamp": "2025-12-03T08:00:00Z",
  "status_summary": {
    "open_incidents": 0,
    "pending_alerts": 3,
    "system_health": "HEALTHY",
    "notes": "Scheduled maintenance tonight 02:00-04:00 UTC"
  }
}
```

### 4.2 Incident Response

#### 4.2.1 Incident Workflow

```
┌─────────────┐    ┌─────────────┐    ┌─────────────┐    ┌─────────────┐
│   Detect    │───▶│   Triage    │───▶│ Investigate │───▶│   Resolve   │
│             │    │             │    │             │    │             │
└─────────────┘    └─────────────┘    └─────────────┘    └──────┬──────┘
                                                                │
                                                                ▼
                                                         ┌─────────────┐
                                                         │ Post-Mortem │
                                                         │             │
                                                         └─────────────┘
```

#### 4.2.2 Incident Severity

| Severity | Description | Response Time | Resolution Time |
|----------|-------------|---------------|-----------------|
| P1 | Service outage | 5 minutes | 1 hour |
| P2 | Degraded performance | 15 minutes | 4 hours |
| P3 | Non-critical issue | 1 hour | 24 hours |
| P4 | Minor issue | 4 hours | 72 hours |

#### 4.2.3 Incident API

```json
POST /api/v1/sentinel/incident/create
{
  "title": "High error rate on Gateway",
  "severity": "P1",
  "affected_services": ["kore-jpm-gateway-v2"],
  "description": "Error rate exceeded 5% threshold",
  "detected_at": "2025-12-03T00:00:00Z",
  "assigned_to": "oncall@korenet.cloud"
}
```

### 4.3 Maintenance Procedures

#### 4.3.1 Scheduled Maintenance

```json
POST /api/v1/sentinel/maintenance/schedule
{
  "title": "Gateway upgrade to v77777.7.77.7.8",
  "start_time": "2025-12-04T02:00:00Z",
  "end_time": "2025-12-04T04:00:00Z",
  "affected_services": ["kore-jpm-gateway-v2"],
  "impact": "Brief service interruption during deployment",
  "notifications": {
    "advance_notice": "24h",
    "channels": ["TEAMS", "EMAIL"]
  }
}
```

#### 4.3.2 Emergency Maintenance

```json
POST /api/v1/sentinel/maintenance/emergency
{
  "title": "Emergency security patch",
  "reason": "Critical vulnerability CVE-2025-XXXX",
  "affected_services": ["ALL"],
  "estimated_duration": "30m",
  "authorization": {
    "approved_by": "cto@korenet.cloud",
    "approval_time": "2025-12-03T00:00:00Z"
  }
}
```

---

## 5. Runbooks

### 5.1 Runbook Library

| Runbook ID | Title | Trigger |
|------------|-------|---------|
| RB-001 | Gateway High Error Rate | Alert: HighErrorRate |
| RB-002 | Ledger High Latency | Alert: HighLatency |
| RB-003 | Pod Restart | Alert: PodNotReady |
| RB-004 | Database Connection Issues | Alert: DBConnectionError |
| RB-005 | Redis Connection Issues | Alert: RedisConnectionError |

### 5.2 Runbook Example

```yaml
# RB-001: Gateway High Error Rate
runbook_id: RB-001
title: Gateway High Error Rate
trigger: Alert HighErrorRate on kore-jpm-gateway-v2

steps:
  - step: 1
    action: Check error logs
    command: |
      kubectl logs -n korenet -l app=kore-jpm-gateway-v2 --tail=100 | grep ERROR
    expected: Identify error pattern

  - step: 2
    action: Check pod status
    command: |
      kubectl get pods -n korenet -l app=kore-jpm-gateway-v2
    expected: All pods Running

  - step: 3
    action: Check resource usage
    command: |
      kubectl top pods -n korenet -l app=kore-jpm-gateway-v2
    expected: CPU < 80%, Memory < 80%

  - step: 4
    action: Check dependencies
    command: |
      kubectl exec -n korenet deploy/kore-jpm-gateway-v2 -- curl -s http://redis:6379/ping
      kubectl exec -n korenet deploy/kore-jpm-gateway-v2 -- curl -s http://rabbitmq:5672
    expected: All dependencies healthy

  - step: 5
    action: Restart if needed
    command: |
      kubectl rollout restart deployment/kore-jpm-gateway-v2 -n korenet
    condition: If steps 1-4 don't identify root cause

escalation:
  after: 30m
  to: senior-engineer@korenet.cloud
```

---

## 6. Integration

### 6.1 External Integrations

| System | Integration Type | Purpose |
|--------|------------------|---------|
| PagerDuty | Webhook | Incident management |
| Teams | Webhook | Notifications |
| Jira | API | Ticket creation |
| ServiceNow | API | ITSM integration |
| Grafana | Data source | Visualization |

### 6.2 API Integration

```json
POST /api/v1/sentinel/integration/configure
{
  "integration_type": "PAGERDUTY",
  "config": {
    "service_key": "{{ secrets.PAGERDUTY_KEY }}",
    "severity_mapping": {
      "P1": "critical",
      "P2": "error",
      "P3": "warning",
      "P4": "info"
    }
  }
}
```

---

## Appendix A: KRPT Command Reference

### Payment Commands

| Command | Description | Example |
|---------|-------------|---------|
| payment new | Create payment | `payment new --rail SWIFT --amount 1000000 --currency USD` |
| payment status | Check status | `payment status TXN-001` |
| payment list | List payments | `payment list --status PENDING --limit 10` |
| payment cancel | Cancel payment | `payment cancel TXN-001` |
| payment trace | Trace payment | `payment trace TXN-001 --level 6` |

### Vault Commands

| Command | Description | Example |
|---------|-------------|---------|
| vault balance | Check balance | `vault balance VLT-001` |
| vault transfer | Transfer funds | `vault transfer --from VLT-001 --to VLT-002 --amount 50000` |
| vault history | Transaction history | `vault history VLT-001 --days 30` |

### System Commands

| Command | Description | Example |
|---------|-------------|---------|
| system status | System health | `system status` |
| system restart | Restart service | `system restart gateway` |
| system logs | View logs | `system logs gateway --tail 100` |

---

## Appendix B: Sentinel API Reference

### Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | /api/v1/sentinel/health | System health |
| GET | /api/v1/sentinel/metrics | Metrics data |
| GET | /api/v1/sentinel/alerts | Active alerts |
| POST | /api/v1/sentinel/incident/* | Incident management |
| POST | /api/v1/sentinel/maintenance/* | Maintenance windows |
| GET | /api/v1/sentinel/runbooks | Runbook library |

---

**Document Control**

| Field | Value |
|-------|-------|
| Document ID | JPM-TOT-VOL10-001 |
| Classification | SOVEREIGN CONFIDENTIAL |
| Author | Kore Collective |
| Approved By | Sovereign Authority |
| Review Date | June 2026 |

---

*This document is the property of Kore Collective Pty Ltd and contains confidential information. Unauthorized distribution is prohibited.*
