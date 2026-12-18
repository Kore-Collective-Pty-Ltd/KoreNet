# Security Architecture - Data Lineage Intelligence (LIN)

> Posture: fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
> exact-arithmetic, read-only / propose-only. `NO_SIGNATURE_NO_TRUST`,
> `NO_SILENT_FAILURES`.

## 1. Trust Boundaries

LIN ingests a lineage inventory (read-only, GET-only upstream client) and emits
signed intelligence to internal fleet consumers over mTLS. It never mutates a
catalog, never archives a dataset, never backfills an upstream, never deprecates
an asset and never edits a lineage edge. Its only outputs are a LICK-signed
`LineageReport`, events, and audit rows.

## 2. STRIDE Summary

| Threat | Vector | Mitigation |
|---|---|---|
| Spoofing | Forged caller / forged report | RS256 JWT bearer (aud `korenet-fleet`, iss `https://auth.korenet.cloud`); every report LICK HMAC-SHA256 signed. |
| Tampering | Altered lineage / gap payload | LICK signature over canonical report; consumers verify before trust. |
| Repudiation | "LIN never flagged this orphan" | correlationId on every call/log/event; append-only `lineage.lineage_report`. |
| Information disclosure | Leaking lineage topology | mTLS, internal-only ingress; lineage metadata only - no PII, no secrets. |
| Denial of service | Oversized inventory | Deterministic bounded graph + scoring; proposals capped per class (`LIN_MAX_PROPOSALS_PER_CLASS`). |
| Elevation of privilege | Attempt to execute remediation | No execution path exists; LIN only PROPOSES gated runbooks. |

## 3. Authentication & Authorization

- **JWT (RS256):** enforced when `LIN_AUTH_ENFORCE=true`. Verified with
  `KORENET_JWT_PUBLIC_KEY`, audience `korenet-fleet`, issuer
  `https://auth.korenet.cloud`, requiring the `exp`, `iat`, `iss` and `aud`
  claims. Missing token => `JWT_MISSING` (401); invalid => `JWT_INVALID` (401);
  no verification key provisioned (or the JWT library unavailable) =>
  `JWT_KEY_NOT_PROVISIONED` (503).
- When `LIN_AUTH_ENFORCE=false`, unverified claims are surfaced with
  `_verified=false` and a default `sub` of `anonymous`.
- Health/readiness probes are unauthenticated.

## 4. Output Integrity - LICK

Every full `LineageReport` is signed HMAC-SHA256 with keyId `lin-lick-primary`
(or `lin-lick-dev` in development), over the canonical JSON of the report body
excluding the signature, carrying `algorithm`, `keyId`, `signature`, `timestamp`,
`nonce`. The lighter `/graph` and `/impact` responses return the computed
graph/impact records without a signature; consumers that require signed
provenance call `/analyze` or `/report`. If the signing key is not provisioned the
service fails closed with `LICK_KEY_NOT_PROVISIONED`.

## 5. Secrets & Identity

All secrets (LICK key `LIN_LICK_KEY`, JWT public key `KORENET_JWT_PUBLIC_KEY`, DB
connection string `KORENET_PG_CONNECTION_STRING`, Service Bus namespace) come from
Azure Key Vault via Workload Identity - never in code, env literals or manifests.
mTLS min TLS 1.3. The built-in development LICK key is honoured only when
`LIN_LICK_ALLOW_DEV_KEY` is explicitly enabled and is never present in a
production deployment.

## 6. Exact Arithmetic

Every lineage and dimension score is a Python `decimal.Decimal`, quantized to four
decimal places with `ROUND_HALF_UP`, serialized as a decimal string. No IEEE 754
float participates in any REST score. (The optional GraphQL surface casts scores to
Float for transport; the signed REST report remains the exact-Decimal source of
record.)

## 7. Fail-Closed Behaviors

| Condition | Error code | HTTP |
|---|---|---|
| LICK signing key absent | `LICK_KEY_NOT_PROVISIONED` | 503 |
| Bearer token absent (auth enforced) | `JWT_MISSING` | 401 |
| Bearer token invalid | `JWT_INVALID` | 401 |
| JWT verification key absent / JWT library unavailable | `JWT_KEY_NOT_PROVISIONED` | 503 |
| Upstream inventory not configured | `UPSTREAM_NOT_CONFIGURED` | 503 |
| Upstream unreachable | `UPSTREAM_UNREACHABLE` | 502 |
| Upstream non-2xx / unparseable body | `UPSTREAM_HTTP_ERROR` | 502 |

Every failure logs structured JSON and publishes to
`korenet-infrastructure-errors` (subject `lin.error.<code>`). Bus publication is
best-effort and never propagates back to the caller.

## 8. Data Classification

Lineage topology metadata only (asset id, name, type, owner, documented flag,
last-updated timestamp, and directed upstream/downstream edges). No cardholder
data, no PII, no credentials.

## 9. Propose-Only Runbooks

LIN proposes only: `RB-LIN-ARCHIVE-ORPHAN-001`, `RB-LIN-BACKFILL-UPSTREAM-001`,
`RB-LIN-DEPRECATE-UNUSED-001`, `RB-LIN-DOCUMENT-LINEAGE-001`. The
`stale_propagation` and `single_point_dependency` gaps are advisory only and have
no automated remediation runbook. Each proposal carries the exact
`CONFIRM RUNBOOK EXECUTION: <id>` phrase. Execution is out of band via the gated
runbook executor with PNR preflight; the confirmation phrase + preflight gate are
never agent-liftable.
