# Security Architecture — Incident Pattern Intelligence (IPI)

> Posture: fail-closed, LICK-signed, JWT-verified, mTLS, non-root, least-privilege,
> exact-arithmetic, read-only / propose-only. `NO_SIGNATURE_NO_TRUST`,
> `NO_SILENT_FAILURES`.

## 1. Trust Boundaries

IPI ingests an incident history (read-only, GET-only upstream client) and emits
signed intelligence to internal fleet consumers over mTLS. It never opens or
resolves an incident, never attaches automation, never creates or edits a runbook
and never tunes an alert. Its only outputs are a LICK-signed `PatternReport`,
events, and audit rows.

## 2. STRIDE Summary

| Threat | Vector | Mitigation |
|---|---|---|
| Spoofing | Forged caller / forged report | RS256 JWT bearer (aud `korenet-fleet`, iss `https://auth.korenet.cloud`); every report LICK HMAC-SHA256 signed. |
| Tampering | Altered cluster / pattern payload | LICK signature over canonical report; consumers verify before trust. |
| Repudiation | "IPI never flagged this cluster" | correlationId on every call/log/event; append-only `incidentpattern.pattern_report`. |
| Information disclosure | Leaking incident posture | mTLS, internal-only ingress; incident metadata only — no PII, no secrets. |
| Denial of service | Oversized history | Deterministic bounded clustering; proposals capped per class (`IPI_MAX_PROPOSALS_PER_CLASS`). |
| Elevation of privilege | Attempt to execute remediation | No execution path exists; IPI only PROPOSES gated runbooks. |

## 3. Authentication & Authorization

- **JWT (RS256):** enforced when `IPI_AUTH_ENFORCE=true`. Verified with
  `KORENET_JWT_PUBLIC_KEY`, audience `korenet-fleet`, issuer
  `https://auth.korenet.cloud`, requiring `exp`, `iat`, `iss`, `aud`. Missing token
  ⇒ `JWT_MISSING` (401); invalid ⇒ `JWT_INVALID` (401); no verification key
  provisioned ⇒ `JWT_KEY_NOT_PROVISIONED` (503). When enforcement is off, unverified
  claims are surfaced with `sub=anonymous` and `_verified=false`.
- Health/readiness probes are unauthenticated.

## 4. Output Integrity — LICK

Every full `PatternReport` is signed HMAC-SHA256 with keyId `ipi-lick-primary`
(or `ipi-lick-dev` in development, only when `IPI_LICK_ALLOW_DEV_KEY=true`),
carrying `algorithm`, `keyId`, `signature`, `timestamp`, `nonce`. The signature
covers the canonical report body excluding the signature field itself. The lighter
`/clusters` and `/patterns` responses return the computed records without a
signature; consumers that require signed provenance call `/analyze` or `/report`.
If the signing key is not provisioned the service fails closed with
`LICK_KEY_NOT_PROVISIONED`.

## 5. Secrets & Identity

All secrets (LICK key, JWT public key, JWT service secret, DB connection string)
come from Azure Key Vault via Workload Identity — never in code, env literals or
manifests. mTLS min TLS 1.3.

## 6. Exact Arithmetic

Every MTTR, recurrence-rate and driver-score value is a Python `decimal.Decimal`,
quantized to four decimal places with `ROUND_HALF_UP`, serialized as a decimal
string. No IEEE 754 float participates in any metric.

## 7. Fail-Closed Behaviors

| Condition | Error code | HTTP |
|---|---|---|
| LICK signing key absent | `LICK_KEY_NOT_PROVISIONED` | 503 |
| Bearer token absent (auth enforced) | `JWT_MISSING` | 401 |
| Bearer token invalid | `JWT_INVALID` | 401 |
| JWT verification key absent | `JWT_KEY_NOT_PROVISIONED` | 503 |
| Upstream history not configured | `UPSTREAM_NOT_CONFIGURED` | 503 |
| Upstream unreachable | `UPSTREAM_UNREACHABLE` | 502 |
| Upstream non-2xx / non-JSON | `UPSTREAM_HTTP_ERROR` | 502 |

Every failure logs structured JSON and publishes to `korenet-infrastructure-errors`.

## 8. Data Classification

Incident posture metadata only (incident id, service, category, severity, start /
resolve timestamps, runbook-linked flag, tags). No cardholder data, no PII, no
credentials.

## 9. Propose-Only Runbooks

IPI proposes only: `RB-IPI-ADD-AUTOMATION-001`, `RB-IPI-ADD-RUNBOOK-001`,
`RB-IPI-TUNE-ALERT-001`, `RB-IPI-ESCALATE-CHRONIC-001`. Each proposal carries the
exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase and names `runbooks_execute` as the
execution tool. Execution is out of band via the gated runbook executor with PNR
preflight; the confirmation phrase + preflight gate are never agent-liftable.