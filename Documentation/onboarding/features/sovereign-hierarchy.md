# Sovereign Onboarding Hierarchy (§16–§17)

Spec-to-code map for COUNTRY and KINGDOM onboarding hierarchies. Sovereign
roots auto-initiate child applications for every declared institution slot;
children are ordinary applications linked by `parent_onboarding_id`.

## Components

| Artefact | File |
|---|---|
| Pure engine — slots, validation, tree builder, required-field map | `UniversalOnboarding.Module/Engines/SovereignHierarchyEngine.cs` |
| Orchestration service (`IScopedService`, auto-registered) | `UniversalOnboarding.Module/Services/SovereignOnboardingService.cs` |
| API surface | `UniversalOnboarding.Module/Controllers/SovereignOnboardingController.cs` |
| DDL fragment — parent index + `onboarding.sovereign_children` view | `UniversalOnboarding.Module/sql/028_sovereign.sql` |
| Tests | `UniversalOnboarding.Module.Tests/SovereignOnboardingTests.cs` |

## Slot taxonomies

```
COUNTRY → {CENTRAL_BANK, TREASURY, REGULATORS, MINISTRIES, BANKS,
           STATE_ENTITIES, MUNICIPALITIES, PROGRAMMES}
KINGDOM → {ROYAL_HOUSE, SOVEREIGN_TREASURY, GOVERNMENT, CENTRAL_BANK,
           REGULATORS, SOVEREIGN_FUNDS, FOUNDATIONS, PROJECTS}
```

Child kind/subtype mapping (institution object → child application):

| Source path (`payload.institutions.*`) | Slot (country / kingdom) | Child kind | Child subtype |
|---|---|---|---|
| `centralBank` | CENTRAL_BANK | BANK | `central_bank` |
| `treasury` | TREASURY | ENTITY | `treasury` |
| `regulators[]` | REGULATORS | REGULATOR | `regulator` |
| `ministries[]` | MINISTRIES / GOVERNMENT | ENTITY | `ministry` |
| `banks[]` | BANKS | BANK | `commercial_bank` |
| `stateEntities[]` | STATE_ENTITIES | ENTITY | `state_entity` |
| `municipalities[]` | MUNICIPALITIES | ENTITY | `municipality` |
| `programmes[]` | PROGRAMMES | ENTITY | `programme` |
| `royalHouse` | ROYAL_HOUSE | ENTITY | `royal_house` |
| `royalTreasury` / `sovereignTreasury` | SOVEREIGN_TREASURY | ENTITY | `sovereign_treasury` |
| `government`, `royalCouncil`, `authorities[]`, `delegatedAuthorities[]` | GOVERNMENT | ENTITY | `government` / `royal_council` / `authority` / `delegated_authority` |
| `sovereignFunds[]` | SOVEREIGN_FUNDS | ENTITY | `sovereign_fund` |
| `foundations[]` | FOUNDATIONS | ENTITY | `foundation` |
| `projects[]` / `royalProjects[]` | PROJECTS | ENTITY | `project` |
| `developmentEntities[]` | PROJECTS | ENTITY | `development_entity` |

## Required fields (fail-closed)

- **COUNTRY:** `sovereignAuthority` (object), `currencies[]` (non-empty),
  `dataSovereignty` (object). `centralBank` is recommended, not required.
- **KINGDOM:** `monarch` (object) — satisfied alternately by `houseName`,
  `royalHouse.houseName` or `royalHouse.name` — plus `sovereignFunds[]`
  (non-empty). `royalTreasury` is recommended.

`ValidateSovereignPayload` returns `errors` (block initiation, HTTP 400) and
`missingRecommendedSlots` (advisory — returned on the initiate response and
fed into summary completeness).

## API

- `POST api/onboarding/sovereign` — `{kind: "COUNTRY"|"KINGDOM", payload, entryChannel?}`
  → `201` root IDs + `children[]` (slot, onboardingId, kind, subtype, entityName)
  + `missingRecommendedSlots[]`; `400` on validation errors.
- `GET api/onboarding/sovereign/{id}/tree` — nested JSON tree from
  `parent_onboarding_id` links (`slot` decoded per node).
- `GET api/onboarding/sovereign/{id}/summary` — `{root fields, childrenBySlot,
  populatedSlots, missingSlots, completeness}` where
  `completeness = populatedSlots / declaredSlots` for the kind.

Actor flows via `X-Kore-Actor` header. Children enter through the
`sovereign_invitation` channel and inherit the root jurisdiction unless the
institution object overrides `jurisdiction`.

## Persistence

No new tables. Children are rows in `onboarding.applications` (already
temporal/system-versioned). Slot lineage is stored in payload JSON:

- child: `payload.sovereignSlot`, `payload.parentSovereign`,
  `payload.databaseTopologyHint = "dedicated"`;
- root: `payload.children` — resolved map `slot → [{onboardingId,
  candidateTenantId, kind, subtype, entityName}]`, plus
  `payload.databaseTopologyHint = "dedicated"`.

`sql/028_sovereign.sql` adds `IX_applications_parent` and the
`onboarding.sovereign_children` read view.

## MSSQL topology

Sovereign applications are stamped `databaseTopologyHint = "dedicated"` at
initiation. At DSM generation `DsmService` independently auto-upgrades
COUNTRY/KINGDOM/REGULATOR kinds (and any `*central*` subtype) to `dedicated`
topology before the `sovereign-dedicated-mssql` / `central-bank-dedicated-mssql`
dsm-phase policies verify the outcome — so the hint is belt-and-braces
documentation for operators, not the enforcement point.

## Audit

`SovereignHierarchyInitiated` (root chain, slot counts + missing slots) and
`SovereignChildLinked` per child (entityRef = child onboarding id) are emitted
via `AuditFabric` under the root correlation id.

## Idempotent retry

`payload.idempotencyKey` is forwarded to the root initiation. On replay,
children already linked under the root (matched on kind + subtype +
entityName) are skipped — a retried POST never duplicates hierarchy members.
