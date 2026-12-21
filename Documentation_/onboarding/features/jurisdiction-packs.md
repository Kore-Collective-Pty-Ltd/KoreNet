# Jurisdiction Packs (§32)

Regulatory fact packs keyed by ISO country code, consumed by the policy
engine and template resolution. A pack carries data residency, retention,
KYC tiers, KYB/UBO thresholds, AML screening, privacy framework, sanctions
lists, identifier schemes, regulator and document requirements.

## Spec → code map

| Concern | File |
|---|---|
| `registry.jurisdiction_packs` entity | `Entities/RegistryEntities.cs` — `JurisdictionPackEntity` |
| Seed catalogue (all packs) | `Seeding/CatalogueSeed.cs` — `Jurisdictions()` |
| Idempotent upsert on startup | `Seeding/CatalogueSeedService.cs` |
| MSSQL schema | `sql/001_universal_onboarding_mssql.sql` |

## Coverage

38 packs: the original corridor set (ZA, GB, KE, NG, AE, EU, GLOBAL) plus
extended coverage — African corridors (GH, TZ, UG, RW, BW, NA, ZM, ZW, MZ,
EG, MA, CI, SN, ET, MU), GCC (SA, QA, BH), EU members (DE, FR, NL), CH,
Americas (US, CA, BR, MX) and APAC (SG, HK, IN, JP, AU).

Sovereign jurisdictions pin `residency` to their own data plane and set
`sovereign: true`; EU members carry `gdpr: true`. Packs are seed data —
extending coverage is a `CatalogueSeed` edit, not a schema change.

## Governance

- Packs are read-only reference data at runtime; policy rules reference
  them for residency, retention and sanctions decisions.
- Sovereign onboarding (COUNTRY/KINGDOM/central bank) forces `dedicated`
  MSSQL topology before policy evaluation — the pack declares sovereignty,
  the engine enforces it.
