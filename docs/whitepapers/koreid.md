# KoreID — Identity, Passport and Entitlement

**Module:** `KoreID.Module/`
**Publisher:** Kore Collective (Pty) Ltd (Reg. 2020/118214/07)
**Status:** Production

## 1. Abstract

KoreID is the identity substrate for the KoreNet platform. It issues and
validates the identity artefacts (KorePassport credentials, short-lived
X.509 signer certificates, JWT claims) that every other KoreNet module
consumes. KoreID is consulted before any operation that requires an
authenticated principal — human operator, service account, correspondent
bank, or co-signer — and it is the canonical source of entitlement
information (access level, corridor permissions, rail permissions).

## 2. Scope & Positioning

KoreID **is**:

- The issuer of KoreNet identity credentials.
- The validator of incoming signer certificates and JWTs.
- The store of canonical entitlement ("what can this principal do on which
  rail in which jurisdiction?").
- The integration point for external identity providers (SSO, bank
  federated identities).

KoreID **is not**:

- A KYC/AML engine. That is `Compliance/` and `ComplianceNexus`.
- A secrets vault. Secrets live in Azure Key Vault.
- A session cache. Session state for the portals lives with the portal BFFs.

## 3. Architecture

```
 ┌─────────────┐    ┌──────────────────────────┐
 │ KorePassport│───▶│        KoreID.Module     │
 │  (onboard)  │    │                          │
 └─────────────┘    │  IdentityService          │
                    │  KoreIDService            │
                    │  KoreIDGrpcService (gRPC) │
                    │  UniversalOrchestrator    │
                    └────────┬────────┬────────┘
                             │        │
                             ▼        ▼
                       Common.Fabric  Fabric.Data
                          .Auth       (PostgreSQL)
```

Primary services:

- **IdentityService** — issues short-lived X.509 certificates and signs
  identity tokens.
- **KoreIDService** — CRUD over principals, roles, entitlements.
- **KoreIDGrpcService** — cross-module integration surface.
- **UniversalOrchestratorService / Controller** — entitlement-aware
  orchestration for cross-level operations (see KoreOrchestrator).

## 4. Key Concepts

**KorePassport.** The durable identity record. A passport carries legal
identity fields (name, DOB, nationality), entitlement fields (access level,
corridor list, rail list), and cryptographic fields (enrolment pubkey, PQ
enrolment pubkey).

**Access Level.** One of `Basic`, `Professional`, `Enterprise`,
`WorldExpert`, `Military`, `Omniversal` (also referenced by
KoreOrchestrator). Levels are hierarchical and gate feature availability.

**Short-Lived Certificate.** X.509 with ~15-minute validity issued on
demand for signers participating in a multi-signature quorum. Pinned to
the vault and the transaction id.

**Identity JWT.** The token used for module-to-module calls. Signed with a
LICK-derived key; carries principal id, access level, and a `lick_sig`
claim bound to the request hash.

**PQ Enrolment.** Optional post-quantum enrolment (Dilithium3-SHA3) stored
alongside the classical ECDSA key to allow hybrid signing during the PQ
migration.

## 5. Public Interfaces

### 5.1 REST

| Method | Path | Purpose |
|--------|------|---------|
| POST | `/api/koreid/principals` | Enrol a new principal |
| GET | `/api/koreid/principals/{id}` | Read principal |
| POST | `/api/koreid/principals/{id}/certificates` | Issue short-lived cert |
| POST | `/api/koreid/tokens` | Mint identity JWT |
| POST | `/api/koreid/tokens/validate` | Validate a token |
| GET | `/api/koreid/entitlements/{principalId}` | Read entitlements |

### 5.2 gRPC (`koreid.proto`)

- `EnrolPrincipal`, `GetPrincipal`, `IssueCertificate`, `MintToken`,
  `ValidateToken`, `GetEntitlements`, `RevokeCertificate`.

## 6. Security & Compliance

- **Hybrid signing.** Tokens and certificates may be signed with ECDSA
  plus Dilithium3 in parallel. Validators accept either while the PQ
  migration is in flight.
- **OCSP stapling.** Certificate validity is checked via OCSP with short
  cache TTLs.
- **LICK binding.** Every issued credential embeds a `lick_sig` that binds
  it to an operational policy version. Credentials cannot outlive their
  policy.
- **Revocation.** CRL + OCSP; also a Service Bus fan-out so dependent
  modules can purge their caches within seconds.
- **Audit.** Every enrolment, issuance, and revocation is audited and
  anchored via KoreChain.

## 7. Data & Persistence

Stored in PostgreSQL via `Fabric.Data`. Sensitive fields (enrolment
private keys, if server-held for delegated signing) are wrapped by Azure
Key Vault keys; the module never stores raw private keys in the database.

## 8. Operations

- **Deployment.** AKS workload under `Infrastructure/helm/koreid/`.
- **Configuration.** Issuer, validity windows, and signing key references
  configured in `appsettings.json` + Key Vault.
- **Observability.** Token-issue rate, cert-issue latency, OCSP hit rate,
  revocation propagation latency.

## 9. Integration Points

- **Upstream.** KorePassport.Module, AdminPortal, CardManagementPortal BFF.
- **Downstream.** All KoreNet modules that need authenticated calls —
  which is to say, all of them — via `Common.Fabric.Auth`.

## 10. References

- `KoreID.Module/Services/`
- `KoreID.Module/Controllers/`
- `KoreID.Module/Protos/koreid.proto`
- `KorePassport.Module/`
- `Common.Fabric/Auth/`
