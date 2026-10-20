# Universal Banker

Universal Banker separates professional competence from permission to act.
KCUB, IKUB and KCUB-TL credentials do not grant bank access by themselves.

## Implementation

- `UniversalBankerEntities` maps credentials, licences, competencies, missions,
  mandates, scoped limits and institution acceptance to the `onboarding` SQL
  schema. EF configurations are discovered by the existing context.
- `UniversalBankerAuthorityEngine` checks current evidence, tenant and
  institution identity, endorsement, scope, exact financial limit, mission
  status and a fresh operation-bound control decision. Explicit prohibitions
  override an allowed scope.
- `UniversalBankerService` reads current authority records for each request,
  records an audit entry and queues a lifecycle event. Relational evaluation
  uses a serializable transaction; revocation is observed on the next read.
- `UniversalBankerCurriculumEngine` reuses the academy catalogue and adds
  designation-specific courses. `UniversalBankerAcademyService` assigns those
  courses without issuing certification or granting authority.
- Assessment requires passing scores, practical checks and independent review.
  Integrity findings prevent an award. Simulation, mission transitions,
  desired-permission comparison and evidence projection are separate engines.
- Transaction truth is projected independently for payment, settlement,
  beneficiary and reconciliation dimensions. Inference is not confirmation;
  missing, stale, invalid or conflicting evidence cannot establish authority.

## SQL deployment and rollback

Apply `UniversalOnboarding.Module/sql/050_universal_banker.sql` after the base
onboarding schema. It is rerunnable and obtains a transaction-owned migration
lock. The seven tables use rowversion, UTC datetime2 values, exact identity
collations, constrained states and tenant-bound mission foreign keys.

`UniversalOnboarding.Module/sql/rollback/050_universal_banker.sql` refuses to
drop populated banker tables. Preserve certification and authority evidence;
rollback is only suitable for an empty installation.

## Validation

- `UniversalOnboarding.Module.Tests/UniversalBankerTests.cs` covers authority,
  tenant isolation, revocation, evidence, assessment and SQL model behavior.
- `Scripts/Test-UniversalBankerSql.ps1` creates a disposable Azure SQL (Basic) test database on the KoreNet test server
  and verifies repeat application, constraints, tenant foreign keys, rowversion,
  populated-data rollback rejection and repeat empty rollback. It removes only
  the test database it created.

These are local engineering checks, not production migration evidence. Live
schema changes and service rollouts require the existing confirmed execution
path, immutable images, health gates and rollback evidence.
