# ALIE SLOs and Rate Limits

## Service Level Objectives (SLOs)

### API Latency SLOs

| Endpoint | Method | p95 Latency | p99 Latency | Availability |
|----------|--------|-------------|-------------|--------------|
| `/objectives` | GET (list) | 100ms | 250ms | 99.95% |
| `/objectives` | POST | 150ms | 300ms | 99.95% |
| `/objectives/{id}` | GET | 50ms | 100ms | 99.95% |
| `/objectives/{id}` | PUT | 150ms | 300ms | 99.95% |
| `/objectives/{id}` | DELETE | 100ms | 200ms | 99.95% |
| `/policies` | GET (list) | 100ms | 250ms | 99.95% |
| `/policies` | POST | 150ms | 300ms | 99.95% |
| `/policies/{id}/activate` | POST | 200ms | 500ms | 99.95% |
| `/decisions` | GET (list) | 150ms | 300ms | 99.95% |
| `/decisions/{id}` | GET | 50ms | 100ms | 99.95% |
| `/approvals` | GET (list) | 100ms | 250ms | 99.95% |
| `/approvals/{id}` | POST | 200ms | 500ms | 99.95% |
| `/pep/authorize` | POST | 25ms | 50ms | 99.99% |
| `/executions` | GET (list) | 150ms | 300ms | 99.95% |
| `/executions` | POST | 200ms | 500ms | 99.99% |
| `/executions/{id}` | GET | 50ms | 100ms | 99.95% |
| `/executions/{id}/cancel` | POST | 100ms | 250ms | 99.99% |
| `/events/subscriptions` | GET | 100ms | 250ms | 99.9% |
| `/events/subscriptions` | POST | 200ms | 500ms | 99.9% |
| `/audit/trail` | GET | 500ms | 1000ms | 99.9% |
| `/telemetry/health` | GET | 10ms | 25ms | 99.99% |
| `/telemetry/metrics` | GET | 50ms | 100ms | 99.99% |

### gRPC Service SLOs

| Service | Method | p95 Latency | p99 Latency | Availability |
|---------|--------|-------------|-------------|--------------|
| PEPService | Authorize | 15ms | 35ms | 99.99% |
| ExecutionService | SubmitExecution | 150ms | 400ms | 99.99% |
| ExecutionService | CancelExecution | 80ms | 200ms | 99.99% |
| DecisionService | GetDecision | 30ms | 80ms | 99.95% |
| EventService | Subscribe (stream) | 50ms (first message) | 100ms | 99.9% |
| AuditService | QueryAuditTrail | 300ms | 800ms | 99.9% |
| TelemetryService | GetHealth | 5ms | 15ms | 99.99% |
| TelemetryService | GetMetrics | 30ms | 80ms | 99.99% |

### Event Processing SLOs

| Metric | Target | Measurement |
|--------|--------|-------------|
| Decision-to-execution latency | p95 < 500ms | Time from decision.made event to execution.submitted |
| Event delivery to webhook | p95 < 2000ms | Time from event emission to webhook POST delivery |
| Consumer lag (steady state) | < 1000 messages | Per consumer group, per partition |
| DLQ rate | < 0.01% | Percentage of events landing in DLQ |

### Engine SLOs

| Metric | Target | Description |
|--------|--------|-------------|
| Engine boot time | < 30 seconds | Time from process start to RUNNING state |
| Decision cycle time | p95 < 200ms | Time for one complete decision evaluation cycle |
| Model staleness | < 24 hours | Maximum age of ML model in use |
| Health check response | < 10ms p99 | Readiness and liveness probes |

## Rate Limits

### Default Rate Limits

| Tier | Requests/second | Burst | Applies To |
|------|-----------------|-------|-----------|
| Standard | 100 | 200 | All authenticated principals |
| Elevated | 500 | 1000 | Service accounts with `rate:elevated` scope |
| Internal | 2000 | 5000 | Internal service mesh (mTLS) |

### Per-Endpoint Rate Limits

| Endpoint | Rate Limit | Rationale |
|----------|-----------|-----------|
| `POST /pep/authorize` | 1000/s | Hot path. Must not be a bottleneck. |
| `POST /executions` | 200/s | Execution submission rate bounded by venue throughput. |
| `GET /audit/trail` | 20/s | Expensive query. Rate limited to protect database. |
| `POST /events/subscriptions` | 10/s | Webhook registration is infrequent. |
| All other endpoints | Tier default | Standard rate limiting applies. |

### Rate Limit Headers

Every response includes rate limit information:

| Header | Description | Example |
|--------|-------------|---------|
| `X-RateLimit-Limit` | Maximum requests per window | `100` |
| `X-RateLimit-Remaining` | Remaining requests in current window | `87` |
| `X-RateLimit-Reset` | Seconds until the rate limit window resets | `30` |
| `Retry-After` | Seconds to wait before retrying (on 429) | `5` |

### Backoff Strategy

When receiving a `429 Too Many Requests` response:

1. Read the `Retry-After` header.
2. Wait for the specified duration.
3. Retry the request.
4. If `Retry-After` is not present, use exponential backoff:
   - Base delay: 1 second
   - Multiplier: 2x
   - Max delay: 30 seconds
   - Jitter: random 0-10% of delay
   - Max attempts: 5

```
attempt 1: wait 1.0s  + jitter
attempt 2: wait 2.0s  + jitter
attempt 3: wait 4.0s  + jitter
attempt 4: wait 8.0s  + jitter
attempt 5: wait 16.0s + jitter
(give up after 5 attempts)
```

### Circuit Breaker

For service-to-service calls, implement a circuit breaker:

| Parameter | Value | Description |
|-----------|-------|-------------|
| Failure threshold | 5 consecutive failures | Open circuit after 5 failures |
| Recovery timeout | 30 seconds | Time before half-open state |
| Half-open max requests | 3 | Requests allowed in half-open to test recovery |
| Success threshold | 3 consecutive successes | Close circuit after 3 successes in half-open |
