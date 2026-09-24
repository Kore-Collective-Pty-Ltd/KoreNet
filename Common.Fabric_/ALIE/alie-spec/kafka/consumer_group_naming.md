# ALIE Consumer Group Naming Convention

## Format

```
alie-{service}-cg
```

Where `{service}` is the consuming service's short name.

## Registered Consumer Groups

| Consumer Group | Service | Topics Consumed | Purpose |
|----------------|---------|-----------------|---------|
| `alie-audit-cg` | Audit Trail Service | All `alie.*` topics | Immutable audit log ingestion |
| `alie-webhook-cg` | Webhook Dispatcher | `alie.decisions`, `alie.executions`, `alie.pep` | Fan-out to registered webhook subscribers |
| `alie-settlement-cg` | Settlement Service | `alie.executions` | Post-trade settlement processing |
| `alie-dlq-handler-cg` | DLQ Handler | `alie.dlq` | Failed event triage and retry |
| `alie-analytics-cg` | Analytics Pipeline | `alie.decisions`, `alie.executions` | Real-time analytics and dashboards |
| `alie-compliance-cg` | Compliance Monitor | `alie.pep`, `alie.decisions` | Regulatory compliance monitoring |

## Rules

1. **One consumer group per logical service**. Do not share consumer groups across services.
2. **Consumer group names are immutable** once deployed. Changing a group name resets offsets.
3. **Prefix all ALIE consumer groups with `alie-`** to enable ACL prefix-based rules.
4. **Suffix with `-cg`** to distinguish from topic names and other resources.
5. **Register new consumer groups** in this document and in `acls.yaml` before deployment.

## Instance IDs

Within a consumer group, each instance should set a stable `group.instance.id` for static membership:

```
{consumer_group}-{pod_name}
```

Example: `alie-audit-cg-alie-audit-pod-0`

This prevents unnecessary rebalances during rolling deployments.

## Offset Management

| Setting | Value | Rationale |
|---------|-------|-----------|
| `auto.offset.reset` | `earliest` | Ensure no events are missed on first deploy |
| `enable.auto.commit` | `false` | Manual commit after successful processing |
| `max.poll.records` | 100 | Default batch size; tunable per service |
| `session.timeout.ms` | 30000 | 30-second session timeout |
| `heartbeat.interval.ms` | 10000 | 10-second heartbeat |
