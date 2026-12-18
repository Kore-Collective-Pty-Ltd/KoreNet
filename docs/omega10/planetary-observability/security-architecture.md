# POM — Security & Zero-Trust Architecture

The Planetary Observability Mesh is **read-only and shadow-mode**. It computes
planet-scale observability intelligence and proposes gated remediation runbooks,
but performs **no state changes** — it never fails over a region, shifts
traffic, scales, restarts, or moves money. It handles no monetary values at all.
It inherits the KoreNet uniform quantum-sovereign identity contract and the
Q.U.E.S.T. controls (mTLS + JWT + KoreID) and is fail-closed on every boundary.

## Threat model summary

| Asset | Threat | Control |
|-------|--------|---------|
| Fleet observability data | Unauthorized read | RS256 JWT (env-gated, fail-closed when enforced) + mTLS ingress; RBAC-scoped Workload Identity for the read-only upstream call |
| Planetary reports | Tampering / forgery | LICK HMAC-SHA256 signature over the canonical report on every authoritative response |
| Remediation runbooks | Auto-execution | POM **cannot** change state; proposals carry only `runbookId` + confirmation phrase; execution is gated by the runbook-executor + PNR preflight |
| Upstream snapshot | Fabricated data | Missing / bad upstream fails closed (`UPSTREAM_NOT_CONFIGURED`, `UPSTREAM_BAD_PAYLOAD`) — POM never invents a snapshot |
| Secrets (JWT public key / LICK key / PG / upstream creds) | Leakage | Key Vault only via CSI + Workload Identity; never in code/env/manifests; dev LICK key allowed only when `POM_LICK_ALLOW_DEV_KEY=true` (never in prod) |
| Error channel | Silent failure | Mandatory routing to `korenet-infrastructure-errors` (`NO_SILENT_FAILURES`) |

## Zero-trust boundaries

```mermaid
flowchart TB
  subgraph Client [Fleet operator / agent / Copilot]
    A[Request + JWT]
  end
  A -->|mTLS 1.3 + client cert| ING[NGINX ingress: verify client cert]
  ING --> AUTH{JWT verify RS256 iss+aud+exp when POM_AUTH_ENFORCE}
  AUTH -- invalid/missing --> R[401/503 fail-closed]
  AUTH -- valid/not-enforced --> POM[POM service]
  POM -->|Workload Identity, GET only| API[KoreNet Fleet API]
  POM -->|Key Vault CSI| KV[(Key Vault)]
  POM -->|owned schema only| PG[(PostgreSQL pom.*)]
  POM -->|LICK-signed events| SB[(Service Bus)]
  POM -. proposes only .-> RBX[runbook-executor]
  RBX --> PNR{PNR preflight + confirmation phrase}
```

## Authentication (Q.U.E.S.T.)

`pom/security.py` implements `JwtVerifier`. Enforcement is gated by
`POM_AUTH_ENFORCE` (default `false`). When enforced, a bearer token is
**required** (`JWT_MISSING`, 401), the RS256 public key must be provisioned
(`JWT_KEY_NOT_PROVISIONED`, 503), and the token is decoded requiring `exp`,
`iat`, `iss`, and `aud` against `POM_AUTH_ISSUER` / `POM_AUTH_AUDIENCE`
(`JWT_INVALID`, 401 otherwise). Production must enable `POM_AUTH_ENFORCE`.

## Report integrity (LICK)

Every authoritative report is signed by `LickSigner` with HMAC-SHA256 over a
canonical, sorted-key, separator-normalised JSON serialisation of the report
(excluding the signature field itself). The signature envelope carries
`signature`, `timestamp`, `nonce`, `keyId`, and `algorithm=HMAC-SHA256`. If no
LICK key is provisioned, signing raises `LICK_KEY_NOT_PROVISIONED` (503) — the
report is never returned unsigned (`NO_SIGNATURE_NO_TRUST`).

## No-state-change prohibition (absolute)

POM has **no** code path that fails over, shifts traffic, scales, restarts,
funds, transfers, or otherwise mutates any system. Its only "action" surface is
the `proposals` array (`RB-REGION-FAILOVER-PROPOSE-001`,
`RB-TRAFFIC-SHIFT-PROPOSE-001`), which returns runbook identifiers +
confirmation phrases. Remediation happens exclusively through the
runbook-executor after a human confirms and the PNR preflight passes — per the
tiered-authority policy, these actions are never agent-liftable.

## OWASP Top 10 mapping

| OWASP 2021 | POM mitigation |
|------------|----------------|
| A01 Broken Access Control | JWT + least-privilege identity; read-only upstream; no remediation scopes |
| A02 Cryptographic Failures | LICK HMAC + Key Vault; TLS 1.3 |
| A03 Injection | No dynamic SQL (asyncpg parameterised `$1..$6`); Pydantic validation |
| A04 Insecure Design | Read-only / propose-only; fail-closed upstream and signing |
| A05 Security Misconfiguration | Hardened non-root container; enforced auth in prod; secrets via CSI |
| A06 Vulnerable Components | Pinned deps; ACR image scanning |
| A07 Auth Failures | RS256 required claims; 401/503 on failure |
| A08 Integrity Failures | LICK signature + signed images; OIDC pipelines |
| A09 Logging/Monitoring Failures | Mandatory structured logs + error routing + OTel tracing |
| A10 SSRF | Single configured upstream base URL, GET only |
