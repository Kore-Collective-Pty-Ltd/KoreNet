# ALIE Kafka Conventions

## Topic Naming

All ALIE topics use the prefix `alie.` followed by a domain noun:

```
alie.<domain>
```

| Topic | Domain | Semantics |
|-------|--------|-----------|
| `alie.decisions` | Decision records | Append-only, delete-retained |
| `alie.pep` | PEP authorization events | Append-only, delete-retained |
| `alie.executions` | Execution state changes | Append-only, delete-retained |
| `alie.governance` | Policy and config state | Compacted (latest-per-key) |
| `alie.system` | System lifecycle events | Append-only, delete-retained |
| `alie.dlq` | Dead letter queue | Append-only, delete-retained |

## Partition Key Strategy

Partition keys enforce ordering guarantees. All events related to a single objective are ordered within the same partition.

| Topic | Partition Key | Rationale |
|-------|--------------|-----------|
| `alie.decisions` | `objective_id` | Decisions for an objective are ordered |
| `alie.pep` | `objective_id` | PEP evaluations correlate to objective decisions |
| `alie.executions` | `objective_id` | Execution lifecycle events ordered per objective |
| `alie.governance` | `governance_entity_id` | e.g. `policy:{policy_id}` or `config:{objective_id}` |
| `alie.system` | `event_type` | Group system events by type |
| `alie.dlq` | `original_topic` | Group DLQ entries by source topic |

## Message Format

All messages use the CloudEvents 1.0 envelope (see `events/cloudevents.envelope.schema.json`).

Required CloudEvents extensions:

| Extension | Required | Description |
|-----------|----------|-------------|
| `correlation_id` | Yes | End-to-end correlation across decision-to-execution chain |
| `partitionkey` | Yes | Must match the Kafka record key |
| `traceparent` | No | W3C Trace Context for distributed tracing |

## Ordering Guarantees

- **Per-objective ordering**: guaranteed within a single partition (same `objective_id` key).
- **Cross-objective ordering**: NOT guaranteed. Do not assume global ordering across objectives.
- **Cross-topic ordering**: NOT guaranteed. Use `correlation_id` to reconstruct event chains across topics.

## At-Least-Once Delivery

All producers use `acks=all` and `enable.idempotence=true`.

Consumers must handle duplicates:
1. Maintain a dedupe store keyed on CloudEvents `id` (UUID).
2. Retention: at least 48 hours (matches idempotency window + buffer).
3. On duplicate detection, log and skip without error.

## Compression

All topics use `zstd` compression. Producers should set `compression.type=zstd` in their configuration.
