# Operational Registries (§2 systems of record)

The remaining §2 MSSQL systems of record — ten `registry`-schema tables with a
single dispatcher service and API surface. MSSQL-only per the module contract;
DDL lives in `sql/034_operational_registries.sql`.

## Spec → code map

| §2 registry | Table | Entity (`Entities/OperationalRegistryEntities.cs`) |
|---|---|---|
| Notification | `registry.notifications` | `NotificationEntity` |
| SLA | `registry.sla_definitions` | `SlaDefinitionEntity` |
| Support | `registry.support_cases` | `SupportCaseEntity` |
| Integration | `registry.integrations` | `IntegrationRegistryEntity` |
| Configuration | `registry.configuration_items` | `ConfigurationItemEntity` |
| Document Metadata | `registry.document_metadata` | `DocumentMetadataEntity` |
| Credential Metadata | `registry.credential_metadata` | `CredentialMetadataEntity` |
| Certificate | `registry.certificates` | `CertificateRegistryEntity` |
| Role | `registry.roles` | `RoleDefinitionEntity` |
| Permission | `registry.permissions` | `PermissionEntity` |

| Concern | Implementation |
|---|---|
| EF registration | `IEntityTypeConfiguration<T>` per entity — picked up by `ApplyConfigurationsFromAssembly`; access via `_db.Set<T>()` |
| Service | `Services/OperationalRegistryService.cs` (`IScopedService`, auto-registered) |
| API | `Controllers/OperationalRegistryController.cs` — `api/registries` |
| Tests | `UniversalOnboarding.Module.Tests/OperationalRegistryTests.cs` |
| DDL | `sql/034_operational_registries.sql` |

## Dispatcher

A static, case-insensitive `name → RegistryMeta` map is the whole dispatch.
`UpsertAsync(name, JsonObject, actor)`, `ListAsync(name, tenantId?, take)`,
`GetAsync(name, id)` resolve the name first and **fail closed** with
`ArgumentException` on anything unmapped. Registry names accepted:
`notifications`, `sla-definitions`, `support-cases`, `integrations`,
`configuration`, `documents`, `credentials`, `certificates`, `roles`,
`permissions`.

Upsert is patch-semantics: absent/empty pk → insert; pk present → merge only
the properties contained in the JSON payload. `pk`, `row_version` and creation
timestamps are never copied. Tenant filtering applies to tenant-scoped
registries only.

## Domain rules

| Rule | Enforcement |
|---|---|
| Credential `keyvault_ref` REQUIRED, `kv://` only — never secret material | Service validation + `CK_credmeta_ref_shape` (mirrors `onboarding.credential_requests` invariant) |
| Credential transitions `ACTIVE→ROTATING→ACTIVE|EXPIRED|REVOKED` | Guarded in `ValidateCredential`; EXPIRED/REVOKED terminal |
| Notification `QUEUED→SENT|FAILED(attempts++)`, SUPPRESSED terminal | `SendAsync` + `ValidateNotification`; `FAILED→QUEUED` retry edge allowed |
| Certificate `VALID→EXPIRING(<30d)→EXPIRED` | `MarkExpiredSweepAsync`; REVOKED untouched; renewed EXPIRING→VALID |
| Configuration never overwrite | Upsert inserts `version = max+1` per `(scope, scope_ref, config_key)` |
| Audit every write | `AuditFabric.LogAsync` on every mutation — `REG-*` correlation ids (row's own `correlation_id` where carried) |

## API

| Route | Behaviour |
|---|---|
| `GET api/registries` | Registry names + mapped table + tenant-scoped flag + row counts |
| `GET api/registries/{name}?tenantId=&take=` | List rows (take clamped ≤ 500) |
| `GET api/registries/{name}/{id}` | Single row by pk, 404 when absent |
| `POST api/registries/{name}` | Upsert (patch merge; configuration appends a version) |
| `POST api/registries/notifications/{id}/send` | `{delivered, error?}` → SENT or FAILED(attempts++) |
| `POST api/registries/certificates/sweep` | Expiry sweep → `{evaluated, expired, expiring, renewed}` |

Actor via `X-Kore-Actor` header (default `anonymous`). Validation errors →
`400`; guarded-state violations → `409`.

## Related sections

- §29 drift/§48 credential factory — certificates + credential metadata are the
  records those flows sweep and issue against; this registry is their §2 store.
- §51 — notification rows carry `correlation_id` so delivery joins the
  onboarding audit chain.
- §54 configuration-as-data — `configuration_items` is the versioned store.
