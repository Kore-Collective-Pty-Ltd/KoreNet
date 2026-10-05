# KoreAcademy Curriculum Factory

Build-time discovery, classification, curriculum, question-bank and coverage
generation for repository-backed module evidence:

```powershell
python -m services.koreacademy.factory --dry-run
python -m pytest services\koreacademy\tests\test_factory_release.py -q
```

`--dry-run` runs the complete QA pipeline without writing catalogues. Without
that flag, the CLI exports the registry, curriculum, questions, coverage,
certification graph and QA report to the selected `--data-dir`.

JSON files are generated build artifacts, not a production financial system of
record. Repository-declared deployment metadata is not proof of a healthy live
deployment, SQL migration parity, bank connectivity or learner certification.
QA checks must pass before publishing new artifacts.

The standalone exam engine's default in-memory attempt store is for isolated
evaluation. The portal binds its configured MSSQL store for shared exam forms,
grades, attempts and exposure counters. Importing or testing this library does
not issue a production credential or grant financial authority.

## Portal integration

The factory blueprint exposes the frozen catalogue, coverage and certification
graph through the existing portal authentication layer. Exam grading checks the
candidate before recording grading side effects; an authorized administrative
grade issues a credential to the form's candidate, not the administrator.
Factory imports and registration are required rather than silently omitted.

The canonical whitepaper roster remains 65 units and 390 artifacts.
Supplementary capstone packs are not part of that frozen roster; its tests
validate the exact six files in each canonical unit directory.

Production requires `KOREACADEMY_SQL_CONNECTION_STRING` (or
`KORENET_SQL_CONNECTION_STRING`), an ODBC SQL Server connection projected through
the approved secret path. Missing SQL configuration or SQL errors never fall
back to memory. Unconfigured local development remains explicitly volatile;
it does not pass production readiness.

Provision the `koreacademy` schema through the approved migration service and
apply `services/koreacademy/sql/001_academy_mssql.sql`. The fragment is rerunnable
and does not change permissions or copy legacy data. It requires an approved
data-parity migration before a live cutover. No schema is created automatically
by importing the store or starting the application.

`/health/ready` verifies the SQL schema, not just portal liveness. Professional
authority, identity bindings, source-data migration parity and confirmed rollout
remain separate release requirements; local checks do not certify production.
