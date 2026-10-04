# Kore Academy Integration (§50)

Training assignment and certification gating for the Universal Onboarding
Factory. Courses are resolved per trainee by **Role + Capability + Module**
(assignment dimension recorded as `source`: `template | capability | module |
role | jurisdiction`) and **block activation** until complete.

## Spec → code map

| Concern | File |
|---|---|
| Course catalogue entity (`registry.training_courses`) | `Entities/TrainingEntities.cs` — `TrainingCourseEntity` |
| Assignment entity (`onboarding.training_assignments`) | `Entities/TrainingEntities.cs` — `TrainingAssignmentEntity` |
| Role/capability/module → course map (pure) | `Engines/AcademyCurriculumEngine.cs` |
| Assignment, progress, blocking gate, catalogue | `Services/AcademyService.cs` (`IScopedService`, auto-registered) |
| REST surface `api/training/*` | `Controllers/AcademyController.cs` |
| MSSQL schema | `sql/032_academy.sql` |
| Tests | `UniversalOnboarding.Module.Tests/AcademyTests.cs` |

## Curriculum (engine constants)

| Role | Courses |
|---|---|
| `bank_admin` | koreid-fundamentals, security-baseline, banking-operations, iso20022, operations-runbooks |
| `treasury_officer` | treasury-ops, settlement-flows, reconciliation |
| `compliance_officer` | aml-foundations, kyb-practice, sanctions-screening |
| `admin` | security-baseline, platform-operations |
| `default` (fallback) | koreid-fundamentals |

Capability extras: `payments→iso20022`, `settlement→settlement-flows`,
`aml→aml-foundations`, `treasury→treasury-ops`, `kyc→kyb-practice`.
Module extras mirror the same course keys per resolved module.

## Behaviour

- `POST api/training/assign/{onboardingId}` — derives trainee roles from
  `payload.roles[]` (string or `{role, traineeRef|upn|koreId}` objects);
  absent → default role by kind (BANK→bank_admin, TENANT→admin,
  REGULATOR→compliance_officer, …). Upserts rows keyed
  `(onboarding_id, trainee_ref, course_key)` — idempotent, never duplicates.
  Audits `TrainingAssigned` with counts.
- `POST api/training/assignments/{id}/progress` `{state, score}` —
  `COMPLETED` requires `score >= 70`; anything less is recorded `FAILED`
  (fail closed). Audits `TrainingCompleted`/`TrainingProgress`.
- `GET api/training/check/{onboardingId}` — `{complete, outstanding[], allPassed}`;
  `complete=false` while any assignment is `ASSIGNED|IN_PROGRESS|FAILED|EXPIRED`.
  Wired pre-activation (`training.complete` criterion in the Blueprint §23).
- `GET/POST api/training/catalog[/seed]` — catalogue read + idempotent upsert
  of the engine's course definitions into `registry.training_courses`.
- `GET api/training/assignments/{onboardingId}` — assignment list.

## States

`ASSIGNED → IN_PROGRESS → COMPLETED | FAILED | EXPIRED`

Only `COMPLETED` unblocks; `FAILED`/`EXPIRED` remain outstanding until retried
to completion.
