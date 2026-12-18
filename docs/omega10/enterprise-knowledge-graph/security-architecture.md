# EKG — Security & Zero-Trust Architecture

The Enterprise Knowledge Graph is **read-only**. It projects upstream KoreNet
observability into a queryable graph and executes nothing; it never mutates
settlement/ledger/cluster state. It inherits the KoreNet uniform
quantum-sovereign identity contract and the Q.U.E.S.T. controls (mTLS + JWT +
KoreID) and is fail-closed on every boundary.

## Threat model summary

| Asset | Threat | Control |
|-------|--------|---------|
| Graph query surface | Unauthorized read | RS256 JWT + mTLS ingress; RBAC-scoped Workload Identity for upstream projection reads |
| Query results | Tampering / forgery | LICK HMAC-SHA256 signature on every SignedResult envelope |
| Ingest/project/resolve | Unauthorized graph mutation | Control ops require a valid JWT; graph is a projection only (no KoreNet domain writes); resolution defaults to dry-run |
| Secrets (JWT/LICK/PG) | Leakage | Key Vault only via CSI + Workload Identity; never in code/env/manifests |
| Error channel | Silent failure | Mandatory routing to `korenet-infrastructure-errors` |
| Traversal/search | Resource exhaustion (deep/large queries) | Depth capped (`EKG_MAX_TRAVERSAL_DEPTH`) and result nodes capped (`EKG_MAX_RESULT_NODES`); BFS is bounded and deterministic |

## Zero-trust boundaries

```mermaid
flowchart TB
  subgraph Client [Operator / agent / Copilot]
    A[Request + JWT]
  end
  A -->|mTLS 1.3 + client cert| ING[NGINX ingress: verify client cert]
  ING --> AUTH{JWT verify RS256 iss+aud+exp}
  AUTH -- invalid/missing --> R[401/503 fail-closed]
  AUTH -- valid --> EKG[EKG service]
  EKG -->|Workload Identity, GET only| API[KoreNet Observability API]
  EKG -->|Key Vault CSI| KV[(Key Vault)]
  EKG -->|owned schema only| PG[(PostgreSQL ekg.*)]
  EKG -->|LICK-signed events| SB[(Service Bus)]
```

## Data sensitivity

EKG stores entity identifiers and relationships (services, corridors, banks by
BIC, agents, incidents, currencies). It does **not** store PII, PAN, account
numbers, balances, or transaction amounts — only topology. Node properties are
limited to non-sensitive identifying attributes.

## OWASP Top 10 mapping

| OWASP 2021 | EKG mitigation |
|------------|----------------|
| A01 Broken Access Control | JWT + least-privilege identity; no domain write scopes |
| A02 Cryptographic Failures | LICK HMAC + Key Vault; TLS 1.3 |
| A03 Injection | No dynamic SQL (asyncpg parameterised + JSONB); Pydantic validation; enum-validated node/edge types |
| A04 Insecure Design | Read-only/projection-only; bounded traversal; dry-run resolution default |
| A05 Security Misconfiguration | Hardened container; enforced auth in prod; secrets via CSI |
| A06 Vulnerable Components | Pinned deps; ACR image scanning |
| A07 Auth Failures | RS256 required claims; 401/503 on failure |
| A08 Integrity Failures | LICK signature + signed images; OIDC pipelines |
| A09 Logging/Monitoring Failures | Mandatory structured logs + error routing + OTel |
| A10 SSRF | Single configured upstream base URL, GET only |
