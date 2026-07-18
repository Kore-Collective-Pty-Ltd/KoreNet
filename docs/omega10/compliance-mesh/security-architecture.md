# ACM — Security & Zero-Trust Architecture

The AI Compliance Mesh is **read-only and shadow-mode**. It screens, scores,
monitors, and proposes, but makes **no compliance decision** and executes
nothing — it never holds a party, blocks a payment, or files a SAR/STR. It
inherits the KoreNet uniform quantum-sovereign identity contract and the
Q.U.E.S.T. controls (mTLS + JWT + KoreID) and is fail-closed on every boundary.

## Threat model summary

| Asset | Threat | Control |
|-------|--------|---------|
| Compliance/party data | Unauthorized read | RS256 JWT + mTLS ingress; RBAC-scoped Workload Identity for upstream reads |
| Compliance outputs | Tampering / forgery | LICK HMAC-SHA256 signature on every report |
| Remediation runbooks | Auto-decision / auto-filing | ACM **cannot** decide or file; proposals carry only the confirmation phrase; a human compliance officer + runbook-executor act |
| Screening logic | Non-determinism / bias | Deterministic, explainable name-matching + rule engine (auditable AI); every hit records `matchedOn` + score |
| PII | Leakage | ACM stores identifiers + posture only — no full PII at rest; logs never contain PII |
| Secrets (JWT/LICK/PG) | Leakage | Key Vault only via CSI + Workload Identity; never in code/env/manifests |
| Error channel | Silent failure | Mandatory routing to `korenet-compliance-errors` |

## Zero-trust boundaries

```mermaid
flowchart TB
  subgraph Client [Compliance officer / agent / Copilot]
    A[Request + JWT]
  end
  A -->|mTLS 1.3 + client cert| ING[NGINX ingress: verify client cert]
  ING --> AUTH{JWT verify RS256 iss+aud+exp}
  AUTH -- invalid/missing --> R[401/503 fail-closed]
  AUTH -- valid --> ACM[ACM service]
  ACM -->|Workload Identity, GET only| API[KoreNet Compliance API]
  ACM -->|Key Vault CSI| KV[(Key Vault)]
  ACM -->|owned schema only| PG[(PostgreSQL acm.*)]
  ACM -->|LICK-signed events| SB[(Service Bus)]
  ACM -. proposes only .-> RBX[runbook-executor]
  RBX --> HCO{Human compliance officer + confirmation phrase}
```

## Compliance-decision prohibition (absolute)

ACM has **no** code path that holds a party, blocks a payment, files a SAR/STR,
or submits a regulatory return. Its only "action" surface is `getProposals`,
which returns runbook identifiers + confirmation phrases. A human compliance
officer opens any case exclusively through the runbook-executor — screening and
monitoring are decision-support, never decision-making.

## OWASP Top 10 mapping

| OWASP 2021 | ACM mitigation |
|------------|----------------|
| A01 Broken Access Control | JWT + least-privilege identity; no decision/filing scopes |
| A02 Cryptographic Failures | LICK HMAC + Key Vault; TLS 1.3 |
| A03 Injection | No dynamic SQL (asyncpg parameterised); Pydantic validation; enum-validated inputs |
| A04 Insecure Design | Read-only/propose-only; deterministic explainable rules; decision-support only |
| A05 Security Misconfiguration | Hardened container; enforced auth in prod; secrets via CSI |
| A06 Vulnerable Components | Pinned deps; ACR image scanning |
| A07 Auth Failures | RS256 required claims; 401/503 on failure |
| A08 Integrity Failures | LICK signature + signed images; OIDC pipelines |
| A09 Logging/Monitoring Failures | Mandatory structured logs + error routing + OTel |
| A10 SSRF | Single configured upstream base URL, GET only |
