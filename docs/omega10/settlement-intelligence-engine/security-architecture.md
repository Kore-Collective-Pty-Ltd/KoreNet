# SIE — Security & Zero-Trust Architecture

The Settlement Intelligence Engine is a **read-only, propose-only** component.
Its security posture inherits the KoreNet uniform quantum-sovereign identity
contract and the Q.U.E.S.T. controls (mTLS + JWT + KoreID), and it is
**fail-closed** on every security boundary.

## Threat model summary

| Asset | Threat | Control |
|-------|--------|---------|
| Settlement observability data | Unauthorized read | Inbound RS256 JWT (issuer+aud+exp), mTLS at ingress, RBAC-scoped Workload Identity for upstream reads |
| Intelligence outputs | Tampering / forgery | LICK HMAC-SHA256 signature on every authoritative output (NO_SIGNATURE_NO_TRUST) |
| Runbook proposals | Privilege escalation to execution | SIE **cannot** execute; proposals carry only the confirmation phrase; execution gated by runbook-executor + PNR preflight |
| Secrets (JWT/LICK/PG) | Leakage | Key Vault only, mounted via CSI + Workload Identity; never in code/env/manifests |
| Error channel | Silent failure hiding an attack | Mandatory error routing to `korenet-settlement-errors` (NO_SILENT_FAILURES) |
| Model | Poisoning / drift | Deterministic scorer is always the interpretable fallback; ML model is optional, versioned, calibration-monitored |

## Zero-trust boundaries

```mermaid
flowchart TB
  subgraph Client [Fleet agent / operator / Copilot]
    A[Request + JWT]
  end
  A -->|mTLS 1.3 + client cert| ING[NGINX ingress: verify client cert]
  ING --> AUTH{JWT verify RS256\niss+aud+exp}
  AUTH -- invalid/missing --> R401[401/503 fail-closed]
  AUTH -- valid --> SIE[SIE service]
  SIE -->|Workload Identity token, GET only| API[KoreNet Settlement API]
  SIE -->|Key Vault CSI| KV[(Key Vault: JWT/LICK/PG)]
  SIE -->|owned schema only| PG[(PostgreSQL sie.*)]
  SIE -->|LICK-signed events| SB[(Service Bus)]
  SIE -. proposes only .-> RB[runbook-executor]
  RB --> PNR{PNR preflight + confirmation phrase}
```

## Controls detail

1. **Transport** — mTLS v1.3 at ingress (client cert required, depth 2). In
   production the client cert / CA is issued from Key Vault via Workload
   Identity, never inlined.
2. **Authentication** — inbound RS256 JWT validated against
   `iss=https://auth.korenet.cloud`, `aud=korenet-fleet`, and `exp/iat`. When
   `SIE_AUTH_ENFORCE=true` and no public key is provisioned, protected routes
   return **503 fail-closed** (never open).
3. **Authorization** — the SIE managed identity holds only: `AcrPull`,
   `Azure Service Bus Data Sender/Receiver`, `Key Vault Secrets User`. No
   settlement/ledger write role exists anywhere in its assignments.
4. **Integrity** — every report is LICK-signed (HMAC-SHA256 over canonical
   JSON with timestamp+nonce). If the LICK key is unprovisioned and the dev key
   is not explicitly allowed, output is emitted **explicitly marked UNSIGNED**
   (never silently claimed signed) — and signing raises 503 in enforced mode.
5. **Least data** — SIE reads only aggregate settlement observability; it does
   not read PII, PAN, or full account numbers. Logs never contain secrets.
6. **Container hardening** — non-root (uid 1000), `readOnlyRootFilesystem:true`,
   all capabilities dropped, `seccompProfile: RuntimeDefault`, CPU/mem limits,
   PDB + topology spread for resilience.
7. **Supply chain** — images built via ACR (OIDC, no long-lived creds);
   pipelines use federated identity only; dependencies pinned.
8. **Auditability** — every authoritative action emits a structured event with
   `correlationId`; every error routes to the mapped Service Bus topic with
   `severity`, `component`, and `correlationId`.

## OWASP Top 10 mapping

| OWASP 2021 | SIE mitigation |
|------------|----------------|
| A01 Broken Access Control | JWT + RBAC least-privilege identity; no write scopes |
| A02 Cryptographic Failures | LICK HMAC + Key Vault; TLS 1.3; no home-rolled crypto beyond standard HMAC/JWT |
| A03 Injection | No dynamic SQL (asyncpg parameterised); no `eval`; Pydantic validation at boundaries |
| A04 Insecure Design | Read-only/propose-only by design; fail-closed defaults |
| A05 Security Misconfiguration | Hardened container; enforced auth in prod; secrets via CSI only |
| A06 Vulnerable Components | Pinned deps; ACR image scanning in pipeline |
| A07 Auth Failures | RS256 with required claims; 401/503 on any failure |
| A08 Integrity Failures | LICK signature + signed images; OIDC pipelines |
| A09 Logging/Monitoring Failures | Mandatory structured logs + error routing + OTel metrics |
| A10 SSRF | Only a single, configured upstream base URL is ever called (GET) |
