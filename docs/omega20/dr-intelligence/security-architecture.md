# Security Architecture — Backup & DR Readiness Intelligence (DR)

> Posture: fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
> exact-arithmetic, read-only / propose-only. `NO_SIGNATURE_NO_TRUST`,
> `NO_SILENT_FAILURES`.

## 1. Trust Boundaries

DR ingests a DR inventory (read-only, GET-only upstream client) and emits signed
intelligence to internal fleet consumers over mTLS. It never mutates backup
configuration, never triggers a backup, never schedules a drill and never
provisions a replica. Its only outputs are a LICK-signed `ReadinessReport`, events,
and audit rows.

## 2. STRIDE Summary

| Threat | Vector | Mitigation |
|---|---|---|
| Spoofing | Forged caller / forged report | RS256 JWT bearer (aud `korenet-fleet`, iss `https://auth.korenet.cloud`); every report LICK HMAC-SHA256 signed. |
| Tampering | Altered readiness / gap payload | LICK signature over canonical report; consumers verify before trust. |
| Repudiation | "DR never flagged this gap" | correlationId on every call/log/event; append-only `drreadiness.readiness_report`. |
| Information disclosure | Leaking DR posture | mTLS, internal-only ingress; backup/DR metadata only — no PII, no secrets. |
| Denial of service | Oversized inventory | Deterministic bounded scoring; proposals capped per class (`DR_MAX_PROPOSALS_PER_CLASS`). |
| Elevation of privilege | Attempt to execute remediation | No execution path exists; DR only PROPOSES gated runbooks. |

## 3. Authentication & Authorization

- **JWT (RS256):** enforced when `DR_AUTH_ENFORCE=true`. Verified with
  `KORENET_JWT_PUBLIC_KEY`, audience `korenet-fleet`, issuer
  `https://auth.korenet.cloud`. Missing token ⇒ `JWT_MISSING` (401); invalid ⇒
  `JWT_INVALID` (401); no verification key provisioned ⇒ `JWT_KEY_NOT_PROVISIONED`.
- Health/readiness probes are unauthenticated.

## 4. Output Integrity — LICK

Every full `ReadinessReport` is signed HMAC-SHA256 with keyId `dr-lick-primary`
(or `dr-lick-dev` in development), carrying `algorithm`, `keyId`, `signature`,
`timestamp`, `nonce`. The lighter `/resources` and `/gaps` responses return the
computed records without a signature; consumers that require signed provenance
call `/analyze` or `/report`. If the signing key is not provisioned the service
fails closed with `LICK_KEY_NOT_PROVISIONED`.

## 5. Secrets & Identity

All secrets (LICK key, JWT public key, DB connection string) come from Azure Key
Vault via Workload Identity — never in code, env literals or manifests. mTLS
min TLS 1.3.

## 6. Exact Arithmetic

Every readiness and dimension score is a Python `decimal.Decimal`, quantized to
four decimal places with `ROUND_HALF_UP`, serialized as a decimal string. No IEEE
754 float participates in any score.

## 7. Fail-Closed Behaviors

| Condition | Error code | HTTP |
|---|---|---|
| LICK signing key absent | `LICK_KEY_NOT_PROVISIONED` | 503 |
| Bearer token absent (auth enforced) | `JWT_MISSING` | 401 |
| Bearer token invalid | `JWT_INVALID` | 401 |
| JWT verification key absent | `JWT_KEY_NOT_PROVISIONED` | 401 |
| Upstream inventory not configured | `UPSTREAM_NOT_CONFIGURED` | 503 |
| Upstream unreachable | `UPSTREAM_UNREACHABLE` | 502 |
| Upstream non-2xx | `UPSTREAM_HTTP_ERROR` | 502 |

Every failure logs structured JSON and publishes to `korenet-infrastructure-errors`.

## 8. Data Classification

Backup / DR posture metadata only (resource name, tier, backup/RPO/RTO/drill/
retention facts). No cardholder data, no PII, no credentials.

## 9. Propose-Only Runbooks

DR proposes only: `RB-DR-TRIGGER-BACKUP-001`, `RB-DR-TIGHTEN-SCHEDULE-001`,
`RB-DR-SCHEDULE-DRILL-001`, `RB-DR-ADD-REPLICA-001`, `RB-DR-EXTEND-RETENTION-001`.
Each proposal carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase.
Execution is out of band via the gated runbook executor with PNR preflight; the
confirmation phrase + preflight gate are never agent-liftable.
