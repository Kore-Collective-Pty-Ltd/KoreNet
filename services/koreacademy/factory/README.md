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
evaluation, not a multi-replica production datastore. A deployed exam workflow
must bind a durable approved SQL attempt store and authenticated learner,
authorization, audit and credential-issuance controls. Importing or testing this
library does not issue a production credential or grant financial authority.

## Portal integration

The factory blueprint exposes the frozen catalogue, coverage and certification
graph through the existing portal authentication layer. Exam grading checks the
candidate before recording grading side effects; an authorized administrative
grade issues a credential to the form's candidate, not the administrator.
Factory imports and registration are required rather than silently omitted.

The canonical whitepaper roster remains 65 units and 390 artifacts.
Supplementary capstone packs are not part of that frozen roster; its tests
validate the exact six files in each canonical unit directory.

Passing local tests and the factory drift gate is not proof of SQL-only
production persistence. The existing learner store still contains a legacy
PostgreSQL/in-memory implementation, and the default exam attempt store is
in-memory. Do not deploy this new stateful portal surface as a SQL-only release
until its durable SQL adapters, identity bindings and migration evidence are
implemented and verified through the approved production path.
