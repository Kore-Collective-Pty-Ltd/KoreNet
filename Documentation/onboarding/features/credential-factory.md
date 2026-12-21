# Credential Factory (§48)

Issues the credential set an onboarding needs to run inside the KoreNet
sovereign mesh: `kore_id`, `managed_identity`, `workload_identity`,
`service_principal`, `client_cert`, `mtls_cert`, `signing_cert`,
`encryption_cert`.

## The never-store-secrets invariant

**No layer of this feature generates, returns, persists or audits secret
material.** The only artefact issuance produces is an environment-scoped
Key Vault / Workload Identity reference:

```
kv://korenet-{env}/credentials/{onboardingId}/{credType}/{version-guid}
```

- **Service** — `CredentialFactoryService` never touches material; the ref
  is minted by `CredentialPolicyEngine.KeyVaultRef`. Audit `detailJson`
  carries references and metadata only, never payload material.
- **Entity** — `CredentialRequestEntity.KeyVaultRef` is the single
  artefact column; it stays empty while a request is pending approval.
- **Database** — `CK_credreq_ref_shape` fails closed at the boundary:
  `keyvault_ref` must be `''` or match `kv://%`. Anything else is rejected
  by MSSQL itself.
- **Rotation** — mints a *new version segment* inside the kv:// reference;
  nothing else changes hands. Materialisation happens downstream in the
  sovereign control plane (Key Vault + Workload Identity), never here.

## Spec → code map

| Concern | Implementation |
|---|---|
| Credential types / states | `Engines/CredentialPolicyEngine.cs` → `CredTypes`, `States` |
| DSM → credential set derivation | `CredentialPolicyEngine.RequiredCredentials` (identity→kore_id, modules→workload_identity, apis→mtls_cert, connectors→client_cert, signing→signing_cert, encrypted/isolated DBs→encryption_cert, credentials[]→mapped types) |
| Approval gate | `CredentialPolicyEngine.ApprovalRequired` — signing_cert always; service_principal in production |
| Request validation | `CredentialPolicyEngine.ValidateRequest` — fail closed on unknown type / empty subject / unjustified prod SP |
| Lifetime policy | `CredentialPolicyEngine.ExpiryPolicy` — cert types + SP: 365d validity, rotation due 30d before expiry; identity types: platform-managed, no expiry |
| kv:// reference minting | `CredentialPolicyEngine.KeyVaultRef` |
| Issuance / approve / rotate / revoke / sweep | `Services/CredentialFactoryService.cs` → `IssueAsync`, `ApproveAsync`, `IssueForDsmAsync`, `RotateAsync`, `RevokeAsync`, `ExpirySweepAsync`, `ListAsync` |
| Persistence | `Entities/CredentialFactoryEntities.cs` → `onboarding.credential_requests` + `sql/042_credential_factory.sql` |
| API surface | `Controllers/CredentialFactoryController.cs` — `api/credentials` |
| Tests | `UniversalOnboarding.Module.Tests/CredentialFactoryTests.cs` |

## Lifecycle

```
REQUESTED ──approve──▶ ISSUED ──rotate──▶ ROTATING ──▶ ISSUED (new ref version)
                          │ expires_at < now (sweep)      ▲
                          ▼                               │ rotation_due < now (sweep)
                       EXPIRED ──rotate──▶ ISSUED ────────┘
       any state ──revoke──▶ REVOKED (terminal)
```

- Gated types land as `REQUESTED` with an empty `keyvault_ref`;
  `ApproveAsync` mints the reference and stamps `approved_by`.
- `RotateAsync` refuses `REQUESTED`/`REVOKED`; on success it writes a new
  kv:// version, resets `issued_at`, and re-applies the type's expiry
  policy — `expires_at` +365d, `rotation_due` 30d ahead of expiry.
- `ExpirySweepAsync`: live credential with `expires_at < now` → `EXPIRED`;
  `ISSUED` with `rotation_due < now` → `ROTATING` (flagged for the rotation
  pipeline).
- `IssueForDsmAsync` is idempotent — a live (non-terminal) request already
  tracking a `(credType, subject)` pair is skipped.

## Endpoints

| Method | Route | Purpose |
|---|---|---|
| POST | `api/credentials/issue` | issue one credential; body `{onboardingId, credType, subject, purpose?, environment?}` → `{request, needsApproval}` (gated → `REQUESTED`, no ref) |
| POST | `api/credentials/{id}/approve` | approver (X-Kore-Actor) releases a gated request → `ISSUED` + kv:// ref |
| POST | `api/credentials/{id}/rotate` | new kv:// version segment; `rotation_due` rolls forward |
| POST | `api/credentials/{id}/revoke` | terminal revocation; optional `{reason}` body; ref retained for evidence |
| POST | `api/credentials/dsm/{dsmId}/issue-all` | derive the credential set from a DSM and issue; `{issued, pendingApproval, keyVaultRefs}` |
| GET | `api/credentials/{onboardingId}` | all requests for an onboarding (accepts onboardingId or tenantId) |
| POST | `api/credentials/sweep` | expiry/rotation hygiene → `{expired, rotationFlagged}` |

Actor identity flows via the `X-Kore-Actor` header. Error mapping:
validation → 400, missing onboarding/DSM/request → 404, illegal state
transition → 409.

## Audit

Every material transition is hash-chained into `audit.audit_events` with the
onboarding's correlation id: `CredentialRequested`, `CredentialIssued`,
`CredentialApproved`, `CredentialRotated`, `CredentialRevoked`,
`CredentialExpired`, `CredentialRotationDue`, `CredentialManifestIssued`
(the last carries `dsm_id`/`dsm_version`/`dsm_hash` linkage).
