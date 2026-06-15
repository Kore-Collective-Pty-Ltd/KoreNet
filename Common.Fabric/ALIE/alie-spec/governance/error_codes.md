# ALIE Canonical Error Codes

## Error Response Schema

All API errors follow this structure:

```json
{
  "code": "ALIE-XXXX",
  "message": "Human-readable description.",
  "retryable": true,
  "details": [
    {
      "field": "field_name",
      "reason": "Specific validation failure."
    }
  ]
}
```

## Error Code Registry

### 400 Bad Request

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-4000 | Bad request. | No | Generic malformed request. |
| ALIE-4001 | Missing required header: Idempotency-Key. | No | POST/PUT request missing idempotency key. |
| ALIE-4002 | Invalid idempotency key format. Must be 16-128 characters. | No | Idempotency key too short or too long. |
| ALIE-4003 | Invalid request body. | No | JSON parse error or missing required fields. |
| ALIE-4004 | Invalid query parameter. | No | Unrecognized or malformed query parameter. |
| ALIE-4005 | Invalid page token. | No | Pagination token is expired or malformed. |

### 401 Unauthorized

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-4010 | Authentication required. | No | Missing or invalid Bearer token. |
| ALIE-4011 | Token expired. | Yes | JWT has expired. Re-authenticate and retry. |
| ALIE-4012 | Insufficient scope. | No | Token lacks required scope for this operation. |

### 403 Forbidden

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-4030 | Action forbidden by policy. | No | PEP denied the action. See deny_reasons. |
| ALIE-4031 | Dual-control violation. Same approver cannot approve twice. | No | Attempted dual approval by same principal. |
| ALIE-4032 | Same-role approval prohibited. | No | Both approvers have the same role. |
| ALIE-4033 | PEP attestation expired. | Yes | Attestation token TTL (60s) exceeded. Re-authorize. |

### 404 Not Found

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-4040 | Resource not found. | No | The requested entity does not exist. |

### 409 Conflict

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-4090 | Version conflict. | Yes | expected_version does not match current version. Re-fetch and retry. |
| ALIE-4091 | Idempotent request in flight. | Yes | Another request with the same idempotency key is currently processing. Retry after Retry-After header. |
| ALIE-4092 | Illegal state transition. | No | Requested state change is not valid from current state. See state_machines.md. |
| ALIE-4093 | Resource already exists. | No | Attempted to create a resource that already exists (non-idempotent path). |

### 422 Unprocessable Entity

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-4220 | Idempotency key reused with different payload. | No | Same key, different body. Use a new idempotency key. |
| ALIE-4221 | Schema validation failed. | No | Request body does not conform to the expected JSON Schema. |
| ALIE-4222 | PEP attestation required for execution. | No | Execution submitted without pep_attestation_token. |
| ALIE-4223 | Invalid PEP attestation token. | No | Token is malformed, revoked, or for a different action. |
| ALIE-4224 | Objective has active executions. Cannot archive. | No | All executions must be terminal before archiving. |

### 429 Too Many Requests

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-4290 | Rate limit exceeded. | Yes | Retry after the value in the Retry-After header. |

### 500 Internal Server Error

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-5000 | Internal server error. | Yes | Unexpected server failure. Safe to retry with exponential backoff. |
| ALIE-5001 | PEP service unavailable. | Yes | Policy engine is unreachable. Engine halts per shutdown conditions. |
| ALIE-5002 | Decision engine error. | Yes | ALIE engine encountered an internal error during evaluation. |

### 503 Service Unavailable

| Code | Message | Retryable | Description |
|------|---------|-----------|-------------|
| ALIE-5030 | Service unavailable. | Yes | System is booting, shutting down, or halted. Retry after Retry-After header. |
| ALIE-5031 | Engine halted. | No | Engine is halted due to shutdown condition (e.g., compliance violation). Manual intervention required. |

## HTTP Status to Error Code Mapping

| HTTP Status | Error Codes | Retry Strategy |
|-------------|-------------|----------------|
| 400 | ALIE-4000 through ALIE-4005 | Do not retry. Fix request. |
| 401 | ALIE-4010, ALIE-4011, ALIE-4012 | ALIE-4011 only: re-authenticate, then retry. |
| 403 | ALIE-4030 through ALIE-4033 | ALIE-4033 only: re-authorize via PEP, then retry. |
| 404 | ALIE-4040 | Do not retry. |
| 409 | ALIE-4090, ALIE-4091, ALIE-4092, ALIE-4093 | ALIE-4090: re-fetch, merge, retry. ALIE-4091: wait for Retry-After. |
| 422 | ALIE-4220 through ALIE-4224 | Do not retry. Fix request. |
| 429 | ALIE-4290 | Wait for Retry-After header value, then retry. |
| 500 | ALIE-5000, ALIE-5001, ALIE-5002 | Exponential backoff: 1s, 2s, 4s, 8s, max 30s. Max 5 attempts. |
| 503 | ALIE-5030, ALIE-5031 | ALIE-5030: wait for Retry-After. ALIE-5031: do not retry, escalate. |

## gRPC Status Code Mapping

| gRPC Code | HTTP Equivalent | ALIE Error Codes |
|-----------|----------------|-----------------|
| `INVALID_ARGUMENT` | 400 | ALIE-4000 through ALIE-4005 |
| `UNAUTHENTICATED` | 401 | ALIE-4010, ALIE-4011, ALIE-4012 |
| `PERMISSION_DENIED` | 403 | ALIE-4030 through ALIE-4033 |
| `NOT_FOUND` | 404 | ALIE-4040 |
| `ABORTED` | 409 | ALIE-4090, ALIE-4091, ALIE-4092, ALIE-4093 |
| `FAILED_PRECONDITION` | 422 | ALIE-4220 through ALIE-4224 |
| `RESOURCE_EXHAUSTED` | 429 | ALIE-4290 |
| `INTERNAL` | 500 | ALIE-5000, ALIE-5001, ALIE-5002 |
| `UNAVAILABLE` | 503 | ALIE-5030, ALIE-5031 |
