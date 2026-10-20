# User Onboarding (§21) — spec-to-code map

Domain layer for the `USER` kind of the universal engine. One
`onboarding.applications` row drives the state machine; one
`onboarding.user_profiles` row carries the access posture.

## User types

`employee | administrator | officer | director | contractor |
authorised_representative | customer` — enforced in
`UserAccessEngine.ValidUserTypes`, the `CK_user_profiles_type` check constraint,
and `POST api/onboarding/user` validation.

## Files

| Artefact | Path |
|---|---|
| Entity + EF config | `UniversalOnboarding.Module/Entities/UserProfileEntities.cs` (`onboarding.user_profiles`, picked up by `ApplyConfigurationsFromAssembly`) |
| Pure engine | `UniversalOnboarding.Module/Engines/UserAccessEngine.cs` |
| Service (`IScopedService`, auto-registered) | `UniversalOnboarding.Module/Services/UserOnboardingService.cs` |
| Controller | `UniversalOnboarding.Module/Controllers/UserOnboardingController.cs` (`api/onboarding/user`) |
| MSSQL fragment | `UniversalOnboarding.Module/sql/030_user_profile.sql` |
| Tests | `UniversalOnboarding.Module.Tests/UserOnboardingTests.cs` |

## Endpoints

| Route | Behaviour |
|---|---|
| `POST api/onboarding/user` | `{payload}` → creates application (Kind=USER, subtype=userType) + profile |
| `PUT api/onboarding/user/{id}/roles` | `{roles[], approvedBy?, privilegedAccess?}` → re-evaluates SoD |
| `GET api/onboarding/user/{id}/profile` | profile for the onboarding id |
| `GET api/onboarding/user?type=` | list, optional user-type filter |

## Rules implemented

- **KoreID seam** — `payload.koreIdRef` persists to `user_profiles.kore_id_ref`;
  KoreID stays the identity authority, this module records the reference.
  `identityVerification` evidence stays on the application payload.
- **Segregation of duties** — `UserAccessEngine.EvaluateSod` applies the static
  matrix `initiator↔approver`, `payer↔reconciler`, `admin↔auditor`
  (deterministic, matrix order). Conflicts are written to
  `payload.sodConflicts` + `user_profiles.sod_conflicts_json`, audited as
  `SoDConflictDetected`, and raise `applications.risk_tier` to `MEDIUM`
  (`CRITICAL` when combined with privileged access).
- **MFA forcing** — `RequireMfa` returns true for `administrator`, privileged
  access, signing authority or approval authority; the forced value lands on
  `user_profiles.mfa_required`.
- **Privileged access — fail closed** — `privilegedAccess:true` with explicit
  `mfaRequired:false` is rejected at the service; role-update escalations
  additionally require `approvedBy` and are audited `PrivilegedAccessGranted`
  (revocations audited `PrivilegedAccessRevoked`). The SQL fragment adds
  `CK_user_profiles_priv_mfa` so privileged access can never persist with
  `mfa_required = 0`.
- **Authority & limits** — `signing_authority`, `approval_authority`,
  `transaction_limit_minor` (bigint, minor units) + `currency` (nvarchar(8)).
- **Access review** — `UserAccessEngine.BuildAccessReview` produces the
  deterministic review projection; it is embedded in privileged-access audit
  detail and is the payload a periodic review certifies.
- **Academy training** — `training_assigned` defaults true unless
  `payload.autoAssignTraining == false`.
- **Audit** — `UserProfileCreated`, `SoDConflictDetected`,
  `PrivilegedAccessGranted`, `PrivilegedAccessRevoked`, `UserRolesUpdated`
  via `AuditFabric` (hash-chained, correlation-id mandatory).
- **Idempotency** — honours `payload.idempotencyKey` through
  `OnboardingService.InitiateAsync`; a replayed initiation returns the existing
  profile.

## Storage

`sql/030_user_profile.sql`: `uniqueidentifier` PK, `onboarding_id` unique,
`rowversion`, `datetime2` UTC, check constraints on user type / limit /
privileged-MFA invariant, temporal history (`applications`-style
`SYSTEM_VERSIONING`) since roles and privileged flags are material security
state.
