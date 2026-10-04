# KoreNet Universal Library (§3, §47–§60)

The canonical **library-of-libraries** — one persistent, searchable, versioned,
related, auditable capability graph spanning products, modules, features,
add-ons, party types, templates, roles, Academy, certifications, exams,
connectors, workflows, runbooks, playbooks, policies, controls, dashboards,
data objects, country/regulatory packs and onboarding questions.

The design separates the **business capability layer** (this library) from the
**technical implementation layer** (existing `registry.*` capability/module
catalogues). Business objects carry `technical_mappings_json` (capability keys,
deployable module keys, onboarding template keys) so the two reconcile instead
of duplicating.

```
PARTY TYPE → ONBOARDING TEMPLATE → PRODUCTS → MODULES → FEATURES
  → ADD-ONS / PACKS → ROLES → COURSES → SPECIALTIES → CERTIFICATIONS
  → POLICIES / CONTROLS / INTEGRATIONS → DESIRED STATE
  → OMEGAFULL → OMEGAFINAL → MQSGA
```

## Spec → code map

| Concern | File |
|---|---|
| Entities (`library.objects` / `library.relationships` / `library.tenant_capabilities`) | `Entities/UniversalLibraryEntities.cs` |
| Canonical URIs, truth states, assembly, gaps, search, questions | `Engines/UniversalLibraryEngine.cs` |
| Canonical seed (products→addons + satellite libraries) | `Seeding/UniversalLibrarySeed.cs` |
| Hosted idempotent seeder (auto-registered) | `Seeding/UniversalLibrarySeedService.cs` |
| EF-backed service (`IScopedService`, auto-registered) | `Services/UniversalLibraryService.cs` |
| REST surface `api/library/*` | `Controllers/UniversalLibraryController.cs` |
| MSSQL schema | `sql/049_universal_library.sql` |
| Tests | `UniversalOnboarding.Module.Tests/UniversalLibraryTests.cs` |
| §58 machine-readable export | `GET api/library/export`, `Scripts/export_universal_library.py` |

## Canonical identity (§57)

Every object has a stable `KORE://` URI: `KORE://PRODUCT/CRM`,
`KORE://MODULE/NATIONAL-PAYMENTS/RTGS`, `KORE://FEATURE/CRM/CONTACTS`,
`KORE://ADDON/CENTRAL-BANK/GOLD-RESERVE-ANALYTICS`,
`KORE://TEMPLATE/CENTRAL-BANK/FULL`, `KORE://CERT/REG/AML-SPECIALIST`.

`library.objects` is the single store; `object_type` distinguishes the 23 kinds.
Type-specific payload → `detail_json`; cross-type maps → `mappings_json`
(role / academy / specialty / certification / control / integration / template /
policy / dashboard / runbook / playbook / workflow mappings).

## Capability graph (§51)

Containment is `parent_canonical_id` (product→module→feature/addon). All other
links are rows in `library.relationships`, derived from object fields at seed
time: `DEPENDS_ON | RECOMMENDS | CONFLICTS_WITH | MAPS_TO | REQUIRES | GOVERNS |
TRAINS | CERTIFIES | INTEGRATES | OVERLAYS | EXTENDS | ASSIGNS | SUPPORTS`.
Edges are never deleted by the seeder — operator-curated links survive reseeds.

## Truth states (§47–§49, §62)

`AVAILABLE` lives on the library object. Tenant rows
(`library.tenant_capabilities`) start at `SELECTED` and advance
`SELECTED → CONFIGURED → DEPLOYING → DEPLOYED → CONNECTED → ACTIVE`
(+ `DEGRADED | BLOCKED | RETIRED`).

`DEPLOYED`, `CONNECTED`, `ACTIVE` **require evidence refs**; `ACTIVE` also
requires `verified=true`. Illegal transitions and missing evidence fail closed —
states are earned by evidence, never asserted.

OmegaFinal class per object: `RUNTIME_ORCHESTRATED | EVENT_DRIVEN |
HUMAN_WORKFLOW | REFERENCE_ONLY | ANALYTICS | POLICY | CONFIGURATION |
EXTERNAL_INTEGRATION`. OmegaFull `REGISTERED` means catalogued — never deployed.

## API surface (§56)

| Endpoint | Purpose |
|---|---|
| `GET api/library/objects?type=&category=&limit=` | catalogue browse |
| `GET api/library/object?canonicalId=` / `children?canonicalId=` / `detail?canonicalId=` | resolve / children / marketplace detail (§53–§54) |
| `GET api/library/{products,modules,features,addons,party-types,templates,roles,courses,specialties,certifications,exams,connectors,workflows,runbooks,playbooks,policies,controls,dashboards,data-objects,country-packs,regulatory-packs}` | typed lists |
| `GET api/library/search?q=` | universal search with graph-neighbour expansion (§50) |
| `GET api/library/graph?canonicalId=&depth=` | capability-graph neighbourhood |
| `GET api/library/questions?partyType=` | dynamic questionnaire (§27) |
| `POST api/library/assemble` `{partyType, template?, answers?}` | bounded recommendation → plan + desired-state fragment; **read-only, nothing provisions** |
| `POST api/library/select` `{onboardingId, tenantId?, canonicalIds[]}` | record SELECTED — fail-closed on unknown ids, idempotent |
| `POST api/library/capabilities/{id}/transition` `{state, evidence?}` | evidence-gated truth-state advance; audited |
| `GET api/library/capabilities/{onboardingId}` | tenant capability states |
| `GET api/library/gaps` | §59 gap report with remediation |
| `GET api/library/coverage` | §60 dashboard stats |
| `POST api/library/seed` | re-run idempotent upsert |
| `GET api/library/export` | §58 machine-readable library bundle |

Actor identity flows via `X-Kore-Actor`; every material mutation writes a
hash-chained `AuditFabric` event with a correlation id.

## Gap detection (§59)

`DetectGaps` flags: product-without-modules, module-without-features,
addon-without-parent, capability-without-academy-coverage,
specialty-without-certification, certification-without-exam,
role-without-competence, operational-capability-without-runbook (via mappings),
capability-without-controls (runtime-orchestrated objects), unresolved
references, and duplicate capability codes — each with severity + remediation.

## Seeding

`UniversalLibrarySeedService` (hosted, auto-registered, gated by
`Onboarding:UniversalLibrarySeedEnabled`, default `true`) runs the idempotent
upsert at startup: objects keyed by `canonical_id` refresh in place; derived
edges insert only when missing. `POST api/library/seed` re-runs it on demand.
