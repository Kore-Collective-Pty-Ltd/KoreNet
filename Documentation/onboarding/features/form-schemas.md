# Form Schemas — Configuration-as-Data (§54)

One structured field model per `OnboardingKind` is the single source of truth
for the onboarding UI and the backend validator: the portal renders the exact
schema the API enforces, and the test-suite reads the same catalogue. No
parallel UI-only models, no schema duplication.

## Spec → code map

| Concern | Code |
|---|---|
| Field model + catalogue (`FormSchema`, `FormSection`, `FormField`, `FieldValidation`, `VisibleWhen`, `RequiredGroups`) | `UniversalOnboarding.Module/Engines/FormSchemaEngine.cs` (static, pure, deterministic) |
| JSON-Schema emission, UI hints, payload validation, checksum | `UniversalOnboarding.Module/Services/FormSchemaService.cs` |
| REST surface | `UniversalOnboarding.Module/Controllers/FormSchemaController.cs` |
| Schema | `UniversalOnboarding.Module/sql/043_form_schemas.sql` (comment-only — config-as-data lives in code, not tables) |
| Tests | `UniversalOnboarding.Module.Tests/FormSchemaTests.cs` |

## Rationale

- **One schema, three readers.** `GET api/forms/{kind}/schema` (portal render),
  `POST api/forms/{kind}/validate` (backend enforcement) and
  `FormSchemaTests` all consume `FormSchemaEngine.Schemas`. A rule change —
  new field, new enum member, tightened pattern — lands once and applies to
  rendering, validation and tests simultaneously.
- **In code, not in tables.** Schemas are versioned with the assembly
  (`FormSchemaEngine.Version`) and content-addressed at runtime: each schema
  response carries a SHA-256 `checksum` over canonical JSON (`DsmHasher`),
  stable across calls and usable by the portal as a cache-buster/ETag.
- **Fail closed.** Unknown kinds return `null` → `404`; validation reports
  every violation (`required`, `required_group`, `type`, `enum`, `pattern`,
  `min`, `max`) rather than stopping at the first.

## Validation semantics

- `required` — key absent, empty string or empty array.
- `required_group` — `RequiredGroups` are "at least one of" sets ANDed
  together; BENEFICIARY declares `[iban|account]` AND `[bic|wallet]` (one
  account identifier AND one reachability identifier).
- `type` — scalar vs array shape (multiselect must be an array; a
  non-repeatable scalar rejects arrays) plus per-element scalar checks.
- `enum` — `select`/`multiselect` values must be in `Options` (case-insensitive).
- `pattern`/`min`/`max` — regex and numeric-or-length bounds from `FieldValidation`.
- `visibleWhen` — a hidden field imposes nothing; its content is ignored.

## API

- `GET api/forms` → per-kind `{ kind, sections, fieldCount, requiredFieldCount, requiredGroups }`.
- `GET api/forms/{kind}/schema` → `{ kind, version, checksum, fieldCount, requiredGroups, sections[] }`.
- `GET api/forms/{kind}/ui-hints` → condensed `{ sections[].fields[] : key, label, type, required, order, repeatable, placeholder?, options?, visibleWhen?, layout }`.
- `POST api/forms/{kind}/validate` `{ "payload": {…} }` → `{ kind, valid, errors[] }` (always `200` for a known kind; errors ride in the body).

## Audit

None — read-only surface with no material state change, so no `audit.audit_events`
rows are written by design.
