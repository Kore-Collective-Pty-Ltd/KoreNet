# ALIE DLQ Handler Pseudocode

## Overview

The DLQ handler consumes messages from `alie.dlq`, applies triage logic, and either retries, parks permanently, or escalates to operations.

## Handler Logic

```
FUNCTION handle_dlq_message(record):
    dlq_entry = deserialize(record.value, DLQRecord)

    // Step 1: Deduplicate
    IF dedupe_store.contains(dlq_entry.dlq_record_id):
        LOG("Duplicate DLQ record {id}, skipping.", dlq_entry.dlq_record_id)
        COMMIT(record)
        RETURN

    dedupe_store.put(dlq_entry.dlq_record_id, ttl=48h)

    // Step 2: Classify error
    SWITCH dlq_entry.error.category:

        CASE "validation":
            // Schema validation failure. Cannot be retried without fix.
            LOG_ERROR("Validation failure for event {id}: {msg}",
                      dlq_entry.original_event.id, dlq_entry.error.message)
            park_permanently(dlq_entry)
            alert_ops(severity=WARNING, dlq_entry)

        CASE "deserialization":
            // Corrupt or incompatible payload. Cannot be retried.
            LOG_ERROR("Deserialization failure for event {id}: {msg}",
                      dlq_entry.original_event.id, dlq_entry.error.message)
            park_permanently(dlq_entry)
            alert_ops(severity=WARNING, dlq_entry)

        CASE "processing":
            // Business logic failure. May be transient.
            IF dlq_entry.attempt_count < MAX_RETRY_ATTEMPTS (3):
                delay = exponential_backoff(dlq_entry.attempt_count, base=1s, max=30s)
                SLEEP(delay)
                retry_result = retry_processing(dlq_entry.original_event)
                IF retry_result.success:
                    LOG("Retry succeeded for event {id}", dlq_entry.original_event.id)
                    COMMIT(record)
                    RETURN
                ELSE:
                    update_attempt_count(dlq_entry)
                    republish_to_dlq(dlq_entry)
            ELSE:
                park_permanently(dlq_entry)
                alert_ops(severity=HIGH, dlq_entry)

        CASE "timeout":
            // Dependency timeout. Likely transient.
            IF dlq_entry.attempt_count < MAX_RETRY_ATTEMPTS (3):
                delay = exponential_backoff(dlq_entry.attempt_count, base=5s, max=60s)
                SLEEP(delay)
                retry_result = retry_processing(dlq_entry.original_event)
                IF retry_result.success:
                    LOG("Retry succeeded for event {id}", dlq_entry.original_event.id)
                    COMMIT(record)
                    RETURN
                ELSE:
                    update_attempt_count(dlq_entry)
                    republish_to_dlq(dlq_entry)
            ELSE:
                park_permanently(dlq_entry)
                alert_ops(severity=CRITICAL, dlq_entry)

        CASE "dependency":
            // External dependency failure. Likely needs manual intervention.
            park_permanently(dlq_entry)
            alert_ops(severity=CRITICAL, dlq_entry)

        DEFAULT:
            park_permanently(dlq_entry)
            alert_ops(severity=HIGH, dlq_entry)

    COMMIT(record)


FUNCTION park_permanently(dlq_entry):
    // Write to persistent dead-letter store (Azure PostgreSQL)
    dead_letter_store.insert(dlq_entry)
    metrics.increment("alie.dlq.parked_total",
                      tags={topic: dlq_entry.original_topic,
                            category: dlq_entry.error.category})


FUNCTION alert_ops(severity, dlq_entry):
    // Send alert via Azure Service Bus to operations channel
    alert = {
        severity: severity,
        service: "alie-engine",
        message: "DLQ event requires attention: " + dlq_entry.error.message,
        dlq_record_id: dlq_entry.dlq_record_id,
        original_event_id: dlq_entry.original_event.id,
        original_topic: dlq_entry.original_topic,
        error_category: dlq_entry.error.category,
        attempt_count: dlq_entry.attempt_count,
        timestamp: NOW()
    }
    azure_service_bus.publish("korenet-alerts", alert)
    IF severity == CRITICAL:
        pager.page_oncall("alie-oncall", alert)


FUNCTION exponential_backoff(attempt, base, max):
    delay = MIN(base * (2 ^ (attempt - 1)), max)
    jitter = RANDOM(0, delay * 0.1)
    RETURN delay + jitter
```

## Configuration

| Parameter | Default | Description |
|-----------|---------|-------------|
| `MAX_RETRY_ATTEMPTS` | 3 | Maximum retries before permanent parking |
| `BACKOFF_BASE_PROCESSING` | 1 second | Base delay for processing errors |
| `BACKOFF_BASE_TIMEOUT` | 5 seconds | Base delay for timeout errors |
| `BACKOFF_MAX` | 60 seconds | Maximum backoff delay |
| `DEDUPE_TTL` | 48 hours | Deduplication window |

## Consumer Group

```
group.id: alie-dlq-handler-cg
auto.offset.reset: earliest
enable.auto.commit: false
max.poll.records: 10
```

Manual commit after each record to prevent reprocessing on crash.
