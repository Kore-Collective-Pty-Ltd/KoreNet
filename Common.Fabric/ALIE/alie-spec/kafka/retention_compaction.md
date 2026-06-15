# ALIE Kafka Retention and Compaction Policy

## Retention Strategy

| Topic | Cleanup Policy | Retention | Rationale |
|-------|---------------|-----------|-----------|
| `alie.decisions` | delete | 90 days | Regulatory requirement: decisions queryable for 90 days via Kafka. Long-term archival via audit trail (10 years). |
| `alie.pep` | delete | 90 days | PEP evaluations retained for compliance review. |
| `alie.executions` | delete | 90 days | Execution state changes retained for reconciliation. |
| `alie.governance` | compact | Infinite | Latest policy/config state must always be available. Compaction removes superseded values. |
| `alie.system` | delete | 30 days | System events are operational, not regulatory. 30-day window for incident investigation. |
| `alie.dlq` | delete | 30 days | Failed events retained for debugging. Escalated events are tracked in the audit trail. |

## Compaction Rules (alie.governance)

- **Cleanup policy**: `compact`
- **Min compaction lag**: 1 hour (`min.compaction.lag.ms=3600000`). Prevents compaction of recently written records, allowing consumers to process all intermediate states.
- **Tombstone retention**: 7 days (`delete.retention.ms=604800000`). Tombstones (null-value records) are retained for 7 days so that lagging consumers see deletions.
- **Key format**: `{entity_type}:{entity_id}` (e.g., `policy:POL-001`, `config:OBJ-TREA-USD00001`).

## Segment Configuration

| Topic | Segment Size | Rationale |
|-------|-------------|-----------|
| `alie.decisions` | 1 GiB | High-volume topic; large segments reduce overhead. |
| `alie.pep` | 512 MiB | Medium volume. |
| `alie.executions` | 1 GiB | High-volume during active rebalancing. |
| `alie.governance` | 256 MiB | Low volume; smaller segments enable faster compaction. |
| `alie.system` | 256 MiB | Low volume. |
| `alie.dlq` | 256 MiB | Low volume (ideally empty). |

## Monitoring Alerts

| Metric | Threshold | Action |
|--------|-----------|--------|
| Consumer group lag > 10,000 | Warning | Investigate consumer throughput |
| Consumer group lag > 100,000 | Critical | Page on-call; potential data loss risk |
| DLQ message count > 0 | Warning | Investigate failed events |
| DLQ message count > 100 | Critical | Halt engine and investigate |
| Governance topic size > 1 GiB | Warning | Review compaction effectiveness |
