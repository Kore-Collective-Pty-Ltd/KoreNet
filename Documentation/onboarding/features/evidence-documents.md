# Evidence Packs & Generated Documents (§46, §47, §58)

Spec-to-code map for the evidence/document feature set in `UniversalOnboarding.Module`.

## Spec coverage

| Spec | Feature | Implementation |
|---|---|---|
| §58 | Evidence Pack Generator | `Services/EvidencePackService.cs` — assembles the full pack, hashes it via `DsmHasher.HashJson`, persists versioned `EvidencePackEntity` rows (max+1 per onboarding), mirrors a signed `evidence_pack` document, audits `EvidencePackGenerated`. `VerifyAsync` recomputes the canonical SHA-256 and reports `{valid, expected, actual}`. |
| §46 | Document Factory | `Services/DocumentFactoryService.cs` — deterministic JSON + markdown renderers for `application_summary`, `blueprint`, `dsm_summary`, `approval_record`, `go_live_certificate`, `acceptance_certificate`. Each generation writes two rows (one per format) sharing a per-`doc_type` version. Fails closed on unknown types and missing prerequisites (no blueprint, no DSM, not activated, DSM not approved). |
| §47 | Digital Signing | `Entities/DocumentSigning` — `signature = "SHA256:" + HashJson(hash + "|KORE-SIGNING-KEY-REF:" + keyRef)`. The Key Vault **reference** (`Onboarding:DocumentSigningKeyRef` / `KORE_DOCUMENT_SIGNING_KEY_REF`, default `kv://korenet-vault/onboarding/document-signing-key`) participates in the digest; key material is resolved via Key Vault / Workload Identity and is never stored inline. |

## Persistence

- `audit.evidence_packs` — `EvidencePackEntity` (pre-existing in `Entities/LifecycleEntities.cs`), accessed via `_db.EvidencePacks`.
- `audit.generated_documents` — `GeneratedDocumentEntity` in `Entities/DocumentEntities.cs`, registered by `GeneratedDocumentConfiguration` (`IEntityTypeConfiguration<T>` → `ApplyConfigurationsFromAssembly`), accessed via `_db.Set<T>()`. MSSQL DDL: `sql/023_evidence_documents.sql`.

## §58 pack sections

`application`, `legalIdentity` (payload), `approvals` (submission + DSM chains), `template`, `capabilities`, `modules`, `blueprint`, `dsm` (`manifestId`, `version`, `hash`, `state`, `manifest`), `provisioningPlan`, `deploymentEvidence` (audit refs), `validationEvidence` (drift reports), `trainingEvidence` (`payload.training`), `activationApproval`, `osm` (latest), `auditReferences` (id + hash of every audit event), `generatedAt`, `correlationId`.

## API (`Controllers/EvidenceController.cs`)

| Method | Route | Purpose |
|---|---|---|
| POST | `api/onboarding/{id}/evidence-pack` | Generate pack v(n+1) |
| GET | `api/onboarding/{id}/evidence-pack` | List packs |
| GET | `api/onboarding/{id}/evidence-pack/latest` | Latest pack |
| GET | `api/onboarding/{id}/evidence-pack/{packId}` | Pack by id |
| GET | `api/onboarding/{id}/evidence-pack/{packId}/verify` | Recompute hash → `{valid, expected, actual}` |
| POST | `api/onboarding/{id}/documents/{docType}` | Generate signed document (json + markdown rows) |
| GET | `api/documents/{docId}` | Fetch a document |
| GET | `api/onboarding/{id}/documents?docType=` | List documents |

Actor via `X-Kore-Actor` header; correlation IDs carried through `AuditFabric`.

## Tests

`UniversalOnboarding.Module.Tests/EvidencePackTests.cs` — full-lifecycle fixture (bank → ACTIVE) verifying all §58 sections, hash verification + tamper detection, version increments, per-format signing, and fail-closed certificates.
