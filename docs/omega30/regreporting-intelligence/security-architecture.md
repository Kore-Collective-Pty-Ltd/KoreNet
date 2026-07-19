# Regulatory Reporting Intelligence Security Architecture

Omega 30 #35 is a **SHADOW-MODE** regulatory-reporting completeness & timeliness
surveillance service. It reads a reporting snapshot, scores deterministic
findings, and **PROPOSES** remediation. It files nothing, submits nothing to any
regulator, and executes nothing. Security posture centres on fail-closed
behaviour, exact arithmetic, signed outputs, and no-PII.

## STRIDE

| Threat | Surface | Mitigation |
|---|---|---|
| **Spoofing** | Inbound API callers | RS256 JWT verification (`issuer https://auth.korenet.cloud`, audience `korenet-fleet`); fail-closed when `REG_AUTH_ENFORCE=true`. |
| **Tampering** | Report integrity | Every report is LICK HMAC-SHA256 signed (`NO_SIGNATURE_NO_TRUST`); consumers verify before trusting. |
| **Repudiation** | Who saw what | Append-only `reg.reg_report` audit sink (one row per correlationId) + structured JSON logs + Service Bus / Event Grid audit events, all keyed by `correlationId`. |
| **Information disclosure** | Reporting-subject PII | **No PII received, stored, or logged** — only obligation labels, framework codes, filing ids, jurisdictions, scores. |
| **Denial of service** | Analytic endpoints | Stateless workers behind HPA (2–6) + PDB; deterministic bounded scoring; readiness fail-closed. |
| **Elevation of privilege** | Runbook execution | This service only PROPOSES; execution requires the runbook executor (confirmation phrase + PNR preflight) driven by a human reporting officer. |

## Exact arithmetic

Reported values are `Decimal` throughout the engine and serialized as strings.
Completeness ratios, late ratios, and the materiality threshold are compared
exactly — no float rounding is ever applied to a monetary or ratio comparison.

## Fail-closed behaviours

| Condition | Behaviour |
|---|---|
| LICK key not provisioned | Signing endpoints return **503** (`LICK_KEY_NOT_PROVISIONED`). |
| JWT signing/verification key not provisioned (auth enforced) | Return **503** (`JWT_KEY_NOT_PROVISIONED`). |
| JWT missing / invalid (auth enforced) | Return **401** (`JWT_MISSING` / `JWT_INVALID`). |
| Upstream reporting source not configured | `/api/v1/reg/report` returns **503** (`UPSTREAM_NOT_CONFIGURED`). |
| Upstream unreachable / HTTP error | Return **503** (`UPSTREAM_UNREACHABLE` / `UPSTREAM_HTTP_ERROR`). |
| **Any caught error** | Logged as structured JSON **and** published to `korenet-compliance-errors` with `correlationId` + `severity` (NO_SILENT_FAILURES). |

## Propose-only guarantee

The service NEVER files, submits, or blocks. It emits gated proposals only:

| Runbook | Trigger |
|---|---|
| `RB-REG-PROPOSE-FILING-001` | ALERT obligation — draft missing filing(s) for review |
| `RB-REG-COMPLETENESS-REVIEW-001` | MONITOR obligation — open field-completeness review |
| `RB-REG-LATE-SUBMISSION-001` | late-submission finding — escalate timeliness breach |
| `RB-REG-COVERAGE-GAP-001` | ALERT obligation with coverage/submission gap — open jurisdiction-coverage remediation |

Each proposal carries the exact `CONFIRM RUNBOOK EXECUTION: <id>` phrase and the
`executionTool` (`runbooks_execute`). There is no execute path in this service.

## Secrets

All secrets come from Azure Key Vault via Workload Identity (Secret Provider CSI
driver) — never inline in code, manifests, or env literals.

| Env var | Key Vault secret | Purpose |
|---|---|---|
| `REG_LICK_KEY` | `reg-lick-key` | LICK HMAC-SHA256 signing key. |
| `KORENET_JWT_SECRET` | `korenet-jwt-secret` | HS256 inbound JWT verification secret (dev/symmetric). |
| `KORENET_JWT_PUBLIC_KEY` | `korenet-jwt-public-key` | RS256 inbound JWT public key. |
| `KORENET_PG_CONNECTION_STRING` | `korenet-pg-connection-string` | Optional PostgreSQL audit sink. |

The dev-only LICK key is accepted solely when `REG_LICK_ALLOW_DEV_KEY=true`
(tests / local); production requires the Key Vault-provisioned key.
