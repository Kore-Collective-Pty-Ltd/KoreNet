# Security Architecture — Omega 10 Autonomous Incident Commander

> **Absolute prohibition.** AIC performs **no financial or infrastructure
> execution**. It reads fleet signals, correlates them into incidents, and
> *proposes* gated runbooks. It never triggers, approves, reverses, or settles
> a payment, and never mutates a Kubernetes workload. Every proposed runbook is
> PROPOSE-ONLY and requires a human confirmation phrase executed by the
> `runbooks_execute` tool of a separate, gated service.

---

## 1. Trust boundaries

```mermaid
flowchart LR
  subgraph Client["Caller (fleet agent / Copilot / operator)"]
    JWT[RS256 JWT]
  end
  subgraph Mesh["KoreNet mesh (mTLS v1.3)"]
    AIC["Omega 10 AIC\n(read-only)"]
    UP["Fleet Signals API\n(bearer, service JWT)"]
    PG[("PostgreSQL\naic schema")]
    SB["Service Bus\nsentinel-events\nkorenet-infrastructure-errors"]
    KV["Key Vault\nJWT public key · LICK key · PG DSN"]
  end
  JWT -->|Authorization: Bearer| AIC
  AIC -->|verify RS256| KV
  AIC -->|GET signals| UP
  AIC -->|append-only| PG
  AIC -->|events + errors| SB
  AIC -->|LICK sign| KV
```

## 2. Threat model

| # | Threat | Control | Fail mode |
|---|---|---|---|
| T1 | Forged / unauthenticated request | RS256 JWT verification (issuer + audience pinned); enforced in prod | Fail-closed → `JWT_MISSING` (401) then `JWT_KEY_NOT_PROVISIONED` (503) |
| T2 | Tampered incident report downstream | LICK HMAC-SHA256 signature over canonical report body | Missing key → `LICK_KEY_NOT_PROVISIONED` (503) — never emit unsigned |
| T3 | Secret exposure | Secrets only via env / Key Vault; never logged, never in code | N/A |
| T4 | Signal-source spoofing / poisoning | Upstream is a trusted, bearer-authenticated service; AIC never acts, only reports | No execution → no blast radius |
| T5 | Silent failure | Every caught error routes to `korenet-infrastructure-errors` with correlationId | NO_SILENT_FAILURES |
| T6 | Privilege escalation via runbook | Runbooks are PROPOSE-ONLY; confirmation phrase + PNR preflight enforced by `runbooks_execute` | AIC cannot execute |
| T7 | Injection (SQL) | asyncpg parameterised queries only; no string-formatted SQL | N/A |
| T8 | Replay of LICK-signed output | Signature carries timestamp + nonce | Verifier rejects stale/duplicate |

## 3. Authentication & authorization

- **mTLS v1.3** at the mesh edge; client certificate required (issuing CA in Key Vault, per-service cert via Workload Identity).
- **RS256 JWT** validated by `JwtVerifier`: when `AIC_AUTH_ENFORCE=true`, a missing token fails `JWT_MISSING` (401) *before* the key check, and an absent public key fails `JWT_KEY_NOT_PROVISIONED` (503) — fail-closed, never fail-open.
- **Least privilege.** AIC's managed identity has: read Key Vault secrets, send to two Service Bus topics, connect to its own `aic` PostgreSQL schema. It holds **no** execution or payment scopes.

## 4. Signing (LICK)

Every authoritative output — the `IncidentReport` and each `PostIncidentReview` — is signed by `LickSigner` (HMAC-SHA256 over `{timestamp}.{nonce}.{canonical}`, canonical = `json.dumps(sort_keys=True, separators=(",",":"))`). The signature (`{signature, timestamp, nonce, keyId, algorithm=HMAC-SHA256}`) travels with the payload. In production the key is Key Vault-backed; the dev key is only permitted when `AIC_LICK_ALLOW_DEV_KEY=true` (never in prod).

## 5. Secrets management

| Secret | Env var | Source |
|---|---|---|
| JWT public key | `KORENET_JWT_PUBLIC_KEY` | Key Vault |
| LICK signing key | `AIC_LICK_KEY` | Key Vault |
| PostgreSQL DSN | `KORENET_PG_CONNECTION_STRING` | Key Vault |
| Upstream bearer | `AIC_EVENTS_API_BEARER` | Key Vault / Workload Identity |

No secret is ever written to logs, events, or committed to source control.

## 6. OWASP Top 10 (2021) mapping

| Risk | Mitigation in AIC |
|---|---|
| A01 Broken Access Control | RS256 JWT + mTLS; no execution surface |
| A02 Cryptographic Failures | TLS 1.3; LICK HMAC-SHA256; RS256 |
| A03 Injection | Parameterised asyncpg; Pydantic input validation |
| A04 Insecure Design | Read-only / propose-only by design; fail-closed |
| A05 Security Misconfiguration | Non-root container, read-only FS, resource limits |
| A06 Vulnerable Components | Pinned dependency versions |
| A07 Auth Failures | Fail-closed JWT; no anonymous access in prod |
| A08 Integrity Failures | LICK-signed outputs with nonce + timestamp |
| A09 Logging/Monitoring Failures | Structured JSON logs; error routing; OTEL traces |
| A10 SSRF | Single pinned upstream base URL; no user-controlled URLs |
