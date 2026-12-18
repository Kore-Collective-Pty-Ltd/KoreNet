# ALIE Idempotency and Versioning

## Idempotency

### Scope

An idempotency key is scoped to:

```
(endpoint, principal, idempotency_key)
```

- **endpoint**: The API path and method (e.g., `POST /objectives`).
- **principal**: The authenticated identity (JWT `sub` claim).
- **idempotency_key**: A client-generated opaque string, 16-128 characters.

The same idempotency key used by different principals or on different endpoints is treated as distinct.

### Retention Window

| Parameter | Value |
|-----------|-------|
| Retention | 48 hours |
| Storage | Azure Redis Cache with TTL |
| Key format | `idempotency:{endpoint_hash}:{principal}:{idempotency_key}` |

### Replay Semantics

When a request is received with an idempotency key that has been seen within the retention window:

1. **Same payload**: Return the stored response with the original status code and body. No side effects.
2. **Different payload**: Return `422 Unprocessable Entity` with error code `ALIE-4220` ("Idempotency key reused with different payload").
3. **In-flight request**: Return `409 Conflict` with error code `ALIE-4091` ("Request with this idempotency key is currently being processed"). Client should retry after `Retry-After` header value.

### Required Headers

| Header | Required On | Format | Example |
|--------|------------|--------|---------|
| `Idempotency-Key` | All `POST` and `PUT` requests | String, 16-128 chars | `client-abc-20260214-obj001` |

### Error Responses

| Scenario | HTTP Status | Error Code | Retryable |
|----------|------------|------------|-----------|
| Key reused, same payload | Original status | N/A (replay) | N/A |
| Key reused, different payload | 422 | ALIE-4220 | No |
| Key in-flight | 409 | ALIE-4091 | Yes (after Retry-After) |
| Key missing on required endpoint | 400 | ALIE-4001 | No (fix request) |

## Optimistic Concurrency

### Scope

Optimistic concurrency applies to all mutable resources that support `PUT` updates:

- **Objectives** (`PUT /objectives/{objective_id}`)

### Mechanism

1. Each resource carries a monotonically increasing `version` integer.
2. Clients include `expected_version` in the request body.
3. The server compares `expected_version` to the current `version`.
4. If they match, the update is applied and `version` is incremented.
5. If they do not match, the server returns `409 Conflict`.

### Example: Successful Update

```http
PUT /v1/objectives/OBJ-TREA-USD00001
Idempotency-Key: update-obj001-v3-20260214
Content-Type: application/json

{
  "expected_version": 3,
  "targets": {
    "minimum_buffer": 6000000,
    "optimal_range": { "low": 8000000, "high": 18000000 },
    "max_idle": 12000000
  }
}
```

Response (success):
```http
HTTP/1.1 200 OK

{
  "objective_id": "OBJ-TREA-USD00001",
  "version": 4,
  "updated_at": "2026-02-14T15:00:00Z"
}
```

### Example: Version Conflict

```http
PUT /v1/objectives/OBJ-TREA-USD00001
Idempotency-Key: update-obj001-v3-20260214-retry
Content-Type: application/json

{
  "expected_version": 2,
  "targets": { ... }
}
```

Response (conflict):
```http
HTTP/1.1 409 Conflict

{
  "code": "ALIE-4090",
  "message": "Version conflict. Expected version 2 but current version is 4. Re-fetch and retry.",
  "retryable": true,
  "details": [
    {
      "field": "expected_version",
      "reason": "Stale version. Current version is 4."
    }
  ]
}
```

### Conflict Resolution Flow

```
Client fetches resource (version=N)
Client sends PUT with expected_version=N
  ├─ Server version == N → Apply update, return version=N+1
  └─ Server version != N → Return 409 Conflict
       └─ Client re-fetches resource (version=M)
            └─ Client merges changes, retries with expected_version=M
```

## Config Versioning

### Schema Versioning

The `liquidity_objective.schema.json` includes a `schema_version` field (e.g., `1.0.0`). Versioning rules:

| Change Type | Version Bump | Example |
|-------------|-------------|---------|
| New optional field | PATCH | 1.0.0 → 1.0.1 |
| New required field with default | MINOR | 1.0.0 → 1.1.0 |
| Remove field or change type | MAJOR | 1.0.0 → 2.0.0 |
| Rename field | MAJOR | 1.0.0 → 2.0.0 |

### Policy Versioning

Policies are immutable once activated. To change a policy:

1. Create a new policy version (`POST /policies`).
2. New policy enters `PENDING_APPROVAL` state.
3. Requires dual approval (two distinct approvers from authorized roles).
4. Once approved, new policy enters `ACTIVE` state.
5. Previous policy moves to `SUPERSEDED` state.

### Event Type Versioning

Event types include a version suffix (e.g., `alie.decision.made.v1`).

| Change Type | Action |
|-------------|--------|
| New optional field in payload | No version change. BACKWARD compatible. |
| Remove field or change semantics | New event type with `v2` suffix. |
| Deprecation | Emit `alie.schema.deprecation.v1` event. Begin dual-emit window. |
| Sunset | Stop emitting old type after sunset date. |

### Dual-Emit Window

During deprecation, both old and new event types are emitted:

```
Day 0: Deprecation event published
Day 0-90: Both v1 and v2 events emitted
Day 90: v1 event emission stops (sunset)
```

Minimum dual-emit window: 90 days.
