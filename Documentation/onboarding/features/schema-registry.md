# Schema Registry (§52)

Versioned JSON Schema contracts governing every onboarding-facing payload
family: DSM, OSM, initiation payloads, lifecycle events, and
module/capability/template/policy metadata. Rows in
`registry.schema_definitions` are immutable once `PUBLISHED` — evolution is a
new `(schema_key, version)` row gated by the declared compatibility mode
(`backward | forward | full | none`).

## Spec → code map

| Concern | File |
|---|---|
| Entity (`registry.schema_definitions`) | `Entities/SchemaRegistryEntities.cs` — `SchemaDefinitionEntity` |
| Pure validation + compatibility rules | `Engines/SchemaRegistryEngine.cs` (static) |
| Registration, versioning, gating, seed | `Services/SchemaRegistryService.cs` (`IScopedService`, auto-registered) |
| REST surface `api/schemas/*` | `Controllers/SchemaRegistryController.cs` |
| MSSQL schema | `sql/033_schema_registry.sql` |
| Tests | `UniversalOnboarding.Module.Tests/SchemaRegistryTests.cs` |

## Engine subset

`SchemaRegistryEngine` supports a deliberate subset of JSON Schema:
`$schema`/`type` markers, `type` ∈ `object|array|string|number|integer|boolean|null`,
`required`, `properties` (recursive), `enum` (case-insensitive for strings).
`$ref`, combinators, `items`, `additionalProperties`, `pattern`, `format`,
`min*`/`max*`, and type unions are **not** supported — fail closed, not silently
ignored, at document-validation time where detectable.

Compatibility modes:

| Mode | Gate (vs latest PUBLISHED version) |
|---|---|
| `backward` | every previously declared property still declared; previously required still present AND required |
| `forward` | no required property added |
| `full` | backward AND forward |
| `none` | always compatible |

## Behaviour

- `POST api/schemas {key, domain, schema, compatibility, draft?}` — validates
  the document, gates against the latest PUBLISHED version, persists
  `version = max+1` (`DRAFT` when `draft`, else `PUBLISHED`). Audits
  `SchemaRegistered`. Incompatible candidates are rejected `400` with the
  break list (`property_removed:*`, `required_property_not_retained:*`,
  `required_property_added:*`).
- `GET api/schemas?domain=` — catalogue list.
- `GET api/schemas/{key}?version=` — exact version, or latest PUBLISHED
  (falls back to latest of any status when only drafts exist).
- `POST api/schemas/{key}/validate {instance, version?}` — `{valid, errors}`;
  unknown key → `404` (fail closed).
- `POST api/schemas/{key}/deprecate?version=` — `PUBLISHED → DEPRECATED`
  only; audits `SchemaDeprecated`. Re-deprecation → `409`.
- `POST api/schemas/seed` — idempotent upsert of the canonical v1 catalogue.

## Canonical catalogue (v1, seeded)

| Key | Domain | Contract highlights |
|---|---|---|
| `desired-state-manifest` | dsm | `apiVersion` enum `korenet/v1`; `kind` enum `DesiredStateManifest`; metadata requires `manifestId,onboardingId,tenantId,correlationId,templateId,version,hash`; `databases.engine` enum `["MSSQL"]` — mirrors the absolute database standard (§1, §24) |
| `observed-state-manifest` | osm | same envelope, `kind` = `ObservedStateManifest`; `databases.engine` locked to MSSQL |
| `onboarding-initiation` | onboarding | `kind` enum = all `OnboardingKind` values; `entityName` required |
| `event.lifecycle` | event | envelope `eventType` enum = `LifecycleEvents.All` (§51) |
| `event.dsm-generated` | event | envelope restricted to `DSMGenerated` |
| `event.tenant-activated` | event | envelope restricted to `TenantActivated` |
| `event.drift-detected` | event | envelope restricted to `DriftDetected` |
| `module-metadata` | module | `moduleKey,name,version` required; `requiresMssql` boolean |
| `capability-metadata` | capability | `capabilityKey,name,domain` required |
| `template-metadata` | template | `templateKey,name` required; `databaseTopology` enum mirrors templates table |
| `policy-metadata` | policy | `policyKey,name,phase,rule` required; `decision` enum `ALLOW|DENY` |

## Statuses

`DRAFT → PUBLISHED → DEPRECATED`

Only `PUBLISHED` rows participate as the compatibility baseline; deprecation is
a status flip on the immutable row — the document itself never changes.
