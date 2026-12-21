# SHI — Security & Zero-Trust Architecture

The Self-Healing Infrastructure service is **read-only and propose-only**. It
detects and diagnoses platform-health problems and proposes gated remediation
runbooks, but it **cannot** mutate cluster or settlement state. It inherits the
KoreNet uniform quantum-sovereign identity contract and the Q.U.E.S.T. controls
(mTLS + JWT + KoreID) and is fail-closed on every boundary.

## Threat model summary

| Asset | Threat | Control |
|-------|--------|---------|
| Platform health signals | Unauthorized read | RS256 JWT + mTLS ingress; RBAC-scoped Workload Identity for upstream reads |
| Health/remediation outputs | Tampering / forgery | LICK HMAC-SHA256 signature on every authoritative output |
| Remediation runbooks | Auto-execution / privilege escalation | SHI **cannot** execute; proposals carry only the confirmation phrase; execution gated by runbook-executor + PNR preflight; TIER2 never agent-liftable |
| Secrets (JWT/LICK/PG) | Leakage | Key Vault only via CSI + Workload Identity; never in code/env/manifests |
| Error channel | Silent failure masking an incident | Mandatory routing to `korenet-infrastructure-errors` |

## Tiered-authority mapping (remediation)

| Runbook | Action | Risk tier | Autonomy |
|---------|--------|-----------|----------|
| `RB-DEPLOY-RESTART-001` | Restart pods | TIER1 | Proposal only; human confirm |
| `RB-DEPLOY-SCALE-001` | Scale out (≤ HPA max) | TIER1 | Proposal only; human confirm |
| `RB-EVENTFLOW-REPLAY-001` | Replay after producer OK | TIER1 | Proposal only; human confirm |
| `RB-DEPLOY-ROLLBACK-001` | Roll back revision | TIER2 | Proposal only; human confirm; never agent-liftable |
| `RB-NODE-CORDON-001` | Cordon + drain node | TIER2 | Proposal only; human confirm; never agent-liftable |

Even TIER1 remediations are proposals: SHI never calls `runbooks_execute`. The
confirmation phrase (`CONFIRM RUNBOOK EXECUTION: <id>`) + PNR preflight are
required for any execution.

## Zero-trust boundaries

```mermaid
flowchart TB
  subgraph Client [Operator / Autonomous Operator / Copilot]
    A[Request + JWT]
  end
  A -->|mTLS 1.3 + client cert| ING[NGINX ingress: verify client cert]
  ING --> AUTH{JWT verify RS256 iss+aud+exp}
  AUTH -- invalid/missing --> R[401/503 fail-closed]
  AUTH -- valid --> SHI[SHI service]
  SHI -->|Workload Identity, GET only| HAPI[Platform Health API]
  SHI -->|Key Vault CSI| KV[(Key Vault)]
  SHI -->|owned schema only| PG[(PostgreSQL shi.*)]
  SHI -->|LICK-signed events| SB[(Service Bus)]
  SHI -. proposes only .-> RBX[runbook-executor]
  RBX --> PNR{PNR preflight + confirmation phrase}
```

## OWASP Top 10 mapping

| OWASP 2021 | SHI mitigation |
|------------|----------------|
| A01 Broken Access Control | JWT + least-privilege identity; no cluster write scopes |
| A02 Cryptographic Failures | LICK HMAC + Key Vault; TLS 1.3 |
| A03 Injection | No dynamic SQL (asyncpg parameterised); Pydantic validation |
| A04 Insecure Design | Read-only/propose-only by design; fail-closed defaults; tiered authority |
| A05 Security Misconfiguration | Hardened container; enforced auth in prod; secrets via CSI |
| A06 Vulnerable Components | Pinned deps; ACR image scanning |
| A07 Auth Failures | RS256 required claims; 401/503 on failure |
| A08 Integrity Failures | LICK signature + signed images; OIDC pipelines |
| A09 Logging/Monitoring Failures | Mandatory structured logs + error routing + OTel |
| A10 SSRF | Single configured upstream base URL, GET only |
