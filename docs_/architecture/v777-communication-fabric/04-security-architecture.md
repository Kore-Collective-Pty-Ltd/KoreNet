# 04 — Security Architecture

V777 inherits the KoreNet Q.U.E.S.T. security envelope and the uniform quantum-sovereign
identity posture. Nothing here weakens an existing control; it composes them into a single
per-message and per-entity contract.

## Identity stack (every agent carries all of these)

| Layer | Mechanism | Source of truth | Never inline |
|---|---|---|---|
| Sovereign identity | KoreID `KID-<TYPE>-<DOMAIN>-<DATE>-<HASH>` | `koreid_service.py` (Postgres) | ✔ |
| Cross-entity trust | Passport (actor↔entity edge KoreID) | GlobalPassport | ✔ |
| Human/asset binding | Biometrics + eSIM identity | KoreID claims | ✔ |
| Message integrity | LICK HMAC-SHA256 (per-agent key) | Key Vault | ✔ |
| Bearer auth | JWT RS256, iss `auth.korenet.cloud`, aud `korenet-fleet` | Key Vault signing key | ✔ |
| Quantum readiness | PQC-pluggable hybrid certs (Ed25519 + PQC) | sovereign-signing-mcp | ✔ |
| Channel security | mTLS min TLS 1.3, client cert required | Key Vault issuing CA | ✔ |
| Platform auth | M365 + Entra (federated) | Workload Identity | ✔ |

## Per-message trust chain (fail-closed)

```mermaid
sequenceDiagram
  participant S as Sender
  participant M as Mesh transport (mTLS)
  participant R as Receiver
  S->>S: sign LICK(payload) + attach JWT + correlationId
  S->>M: send over mTLS (client cert verified)
  M->>R: deliver
  R->>R: verify mTLS peer cert
  R->>R: validate JWT (RS256, iss/aud/exp)
  R->>R: verify LICK signature (freshness + nonce anti-replay)
  R->>R: resolve KoreID -> ACTIVE? (+passport if cross-entity)
  alt any check fails
    R-->>S: reject 401/403
    R->>R: publish korenet-vault-errors (correlationId, reason)
  else all pass
    R->>R: process, emit ack
  end
```

Rules (MACHINE LAW): `NO_KOREID_NO_DATA`, `NO_SIGNATURE_NO_TRUST`, `NO_EVENT_NO_ACTION`.
An unverifiable message is dropped and routed to `korenet-vault-errors` — never processed.

## Access control model

- **Least privilege** — each managed identity scoped to the minimum RBAC role.
- **JIT + PIM** — elevated roles are time-boxed and require activation.
- **RBAC + ABAC** — role checks plus attribute policy (entity class, data classification,
  corridor, tier). Enforced at the Data Fabric governance plane for data access.
- **Conditional Access** — device/location/risk conditions on human sign-in.
- **Never Global Admin** — no path requires it; no blanket admin assignment exists.

## Authority tiers (who can do what autonomously)

| Tier | Examples | Autonomy |
|---|---|---|
| Tier-0 | Read/observe, SITREP, catalogue lookups | Autonomous |
| Tier-1 | Self-heal, redeploy stateless comms component, subscription renew | Autonomous within guardrails |
| Tier-2 | Payment/settlement/arming/prod-payment rollout | **Never agent-liftable** — confirmation phrase + PNR preflight |

Full definition: [docs/governance/agent-authority-tiers.md](../../governance/agent-authority-tiers.md).

## Secrets

All secrets live in Azure Key Vault, referenced via Workload Identity + CSI driver or SDK
`DefaultAzureCredential`. GitHub Actions use OIDC federated identity — no long-lived
secrets, no `az login --username/--password`. No secret is ever echoed, logged, or
committed.

## Threat routing

| Threat class | Detector | Sink |
|---|---|---|
| Replay / bad signature | LICK verifier | `korenet-vault-errors` |
| Unauthorized data access | Data Fabric governance | `korenet-compliance-errors` |
| Anomalous payment/settlement stream | Sentinel / Sniff Sniff | `korenet-{payment,settlement}-errors` |
| Infra / transport failure | Watchdog / mesh | `korenet-infrastructure-errors` |
