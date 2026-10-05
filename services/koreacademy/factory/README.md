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
