# TOS — Security & Zero-Trust Architecture

The Treasury Operating System is **read-only and shadow-mode**. It computes
treasury intelligence and proposes gated funding runbooks, but performs **no
financial execution** — it never funds, transfers, sweeps, or rebalances. It
inherits the KoreNet uniform quantum-sovereign identity contract and the
Q.U.E.S.T. controls (mTLS + JWT + KoreID) and is fail-closed on every boundary.

## Threat model summary

| Asset | Threat | Control |
|-------|--------|---------|
| Treasury observability data | Unauthorized read | RS256 JWT + mTLS ingress; RBAC-scoped Workload Identity for upstream reads |
| Treasury outputs | Tampering / forgery | LICK HMAC-SHA256 signature on every report |
| Funding runbooks | Auto-execution / value movement | TOS **cannot** move money; proposals carry only the confirmation phrase; execution gated by runbook-executor + PNR preflight |
| FX rates | Fabricated conversion | Missing rate raises `FX_RATE_MISSING` (fail-closed) — never guessed |
| Monetary precision | Rounding/float error | Exact decimal.Decimal throughout; quantized to 0.01; never IEEE-754 float |
| Secrets (JWT/LICK/PG) | Leakage | Key Vault only via CSI + Workload Identity; never in code/env/manifests |
| Error channel | Silent failure | Mandatory routing to `korenet-settlement-errors` |

## Zero-trust boundaries

```mermaid
flowchart TB
  subgraph Client [Treasury operator / agent / Copilot]
    A[Request + JWT]
  end
  A -->|mTLS 1.3 + client cert| ING[NGINX ingress: verify client cert]
  ING --> AUTH{JWT verify RS256 iss+aud+exp}
  AUTH -- invalid/missing --> R[401/503 fail-closed]
  AUTH -- valid --> TOS[TOS service]
  TOS -->|Workload Identity, GET only| API[KoreNet Treasury API]
  TOS -->|Key Vault CSI| KV[(Key Vault)]
  TOS -->|owned schema only| PG[(PostgreSQL tos.*)]
  TOS -->|LICK-signed events| SB[(Service Bus)]
  TOS -. proposes only .-> RBX[runbook-executor]
  RBX --> PNR{PNR preflight + confirmation phrase}
```

## Financial-execution prohibition (absolute)

TOS has **no** code path that initiates a payment, funding, sweep, transfer, or
rebalance. Its only "action" surface is `getProposals`, which returns runbook
identifiers + confirmation phrases. Money moves exclusively through the
runbook-executor after a human confirms and the PNR preflight passes — per the
tiered-authority policy, treasury funding is never agent-liftable.

## OWASP Top 10 mapping

| OWASP 2021 | TOS mitigation |
|------------|----------------|
| A01 Broken Access Control | JWT + least-privilege identity; no funding scopes |
| A02 Cryptographic Failures | LICK HMAC + Key Vault; TLS 1.3 |
| A03 Injection | No dynamic SQL (asyncpg parameterised); Pydantic validation |
| A04 Insecure Design | Read-only/propose-only; exact decimal money; fail-closed FX |
| A05 Security Misconfiguration | Hardened container; enforced auth in prod; secrets via CSI |
| A06 Vulnerable Components | Pinned deps; ACR image scanning |
| A07 Auth Failures | RS256 required claims; 401/503 on failure |
| A08 Integrity Failures | LICK signature + signed images; OIDC pipelines |
| A09 Logging/Monitoring Failures | Mandatory structured logs + error routing + OTel |
| A10 SSRF | Single configured upstream base URL, GET only |
