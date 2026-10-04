# Estate SQL Audit — OMEGAFINAL / OMEGAFULL Master Quantum Sovereign Global Audit

- Generated: `2026-10-04T23:14:04.140660+00:00`
- Engine: `sqlite 3.49.1`
- Database: `estate\sql\estate_audit.db`
- Verdict: **PASS** (54/57 checks passed, 3 informational)

| Check | Metric | Expected | Observed | Status |
|---|---|---|---|---|
| `load.modules` | modules loaded | 11558 | 11558 | PASS |
| `load.states` | state rows loaded | 132285 | 132285 | PASS |
| `load.edges` | dependency edges loaded | 25437 | 25437 | PASS |
| `load.matrix` | completion matrix rows loaded | 11558 | 11558 | PASS |
| `load.gaps` | gap register rows loaded | 183 | 183 | PASS |
| `load.courses` | academy courses loaded | 35 | 35 | PASS |
| `load.exams` | academy exams loaded | 35 | 35 | PASS |
| `load.certifications` | certification tracks loaded | 37 | 37 | PASS |
| `load.omegafull` | omega_full capabilities loaded | 11558 | 11558 | PASS |
| `load.omegafinal` | omega_final convergence rows loaded | 11558 | 11558 | PASS |
| `audit.existence.verified` | AUDIT_EXISTENCE_VERIFIED | 11558 | 11558 | PASS |
| `audit.source.verified` | SOURCE_VERIFIED | 10556 | 10556 | PASS |
| `audit.deploy.config` | DEPLOY_CONFIG_PRESENT | 490 | 490 | PASS |
| `audit.deploy.observed` | DEPLOYED (k8s snapshot) | 433 | 433 | PASS |
| `audit.deploy.ready` | READY_REPLICAS_OBSERVED | 0 | 0 | PASS |
| `audit.integration.connected` | CONNECTED | 1091 | 1091 | PASS |
| `audit.security.secured` | SECURED | 1884 | 1884 | PASS |
| `audit.testing.artifacts` | TEST_ARTIFACTS_PRESENT | 507 | 507 | PASS |
| `audit.build.buildable` | BUILDABLE | 506 | 506 | PASS |
| `audit.build.syntax` | SYNTAX_VERIFIED | 10539 | 10539 | PASS |
| `audit.docs.documented` | DOCUMENTED | 11558 | 11558 | PASS |
| `audit.academy.covered` | ACADEMY_COVERED | 11558 | 11558 | PASS |
| `audit.certification.covered` | CERTIFICATION_COVERED | 11558 | 11558 | PASS |
| `audit.omegafull` | OMEGA_FULL | 11558 | 11558 | PASS |
| `audit.omegafinal` | OMEGA_FINAL | 11558 | 11558 | PASS |
| `audit.production_verified` | PRODUCTION_VERIFIED (policy: 0) | 0 | 0 | PASS |
| `dim.kind.mismatch` | byKind distribution mismatches | 0 | 0 | PASS |
| `dim.category.mismatch` | byCategory distribution mismatches | 0 | 0 | PASS |
| `dim.family.mismatch` | byFamily distribution mismatches | 0 | 0 | PASS |
| `dim.edge_rel.mismatch` | edge-type distribution mismatches | 0 | 0 | PASS |
| `dim.mechanism.mismatch` | omegaFinal mechanism mismatches | 0 | 0 | PASS |
| `dim.gap_severity.mismatch` | gap severity mismatches | 0 | 0 | PASS |
| `dim.gap_type.mismatch` | gap type mismatches | 0 | 0 | PASS |
| `coverage.documentation` | documentation coverage % | 100.0 | 100.0 | PASS |
| `coverage.academy` | academy coverage % | 100.0 | 100.0 | PASS |
| `coverage.tests` | test coverage % | 4.4 | 4.4 | PASS |
| `coverage.deployed` | deployed-observed coverage % | 3.7 | 3.7 | PASS |
| `coverage.audit_indexed` | audit-indexed coverage % | 8.0 | 8.0 | PASS |
| `matrix.fully_complete` | modules completion_pct >= 100 | 11391 | 11391 | PASS |
| `matrix.partial` | modules 0 < completion_pct < 100 | 167 | 167 | PASS |
| `matrix.avg_completion` | average completion % | 99.9 | 99.9 | PASS |
| `matrix.audit_equals_indexed` | matrix.audit=1 minus AUDIT_INDEXED states | 0 | 0 | PASS |
| `integrity.edges_dangling` | edges referencing unknown modules | 0 | 0 | PASS |
| `integrity.modules_no_states` | modules with zero truth-states | 0 | 0 | PASS |
| `integrity.omegafull_orphans` | omega_full rows without a module | 0 | 0 | PASS |
| `integrity.modules_missing_omegafull` | modules missing from omega_full | 0 | 0 | PASS |
| `integrity.certs_missing_course` | certifications whose course_id is unknown | 0 | 0 | PASS |
| `integrity.certs_missing_exam` | certifications whose exam_id is unknown | 0 | 0 | PASS |
| `integrity.capstone_pending` | capstone certifications awaiting course/exam content (info) | — | 2 | INFO |
| `integrity.exams_orphan_course` | exams pointing at unknown course | 0 | 0 | PASS |
| `integrity.courses_artifact_gaps` | course packages with a missing artefact | 0 | 0 | PASS |
| `integrity.convergence_no_mechanism` | convergence rows without a mechanism | 0 | 0 | PASS |
| `convergence.deployed` | convergence deployed flag | 433 | 433 | PASS |
| `convergence.runtime` | runtime-orchestrated units | 5608 | 5608 | PASS |
| `convergence.indexed_only` | indexed-only units | 5201 | 5201 | PASS |
| `convergence.unclassified` | units neither runtime nor indexed-only (info) | — | 5752 | INFO |
| `info.gaps_on_complete` | gap rows on completion_pct>=100 modules (info) | — | 0 | INFO |

## Notes

- The SQL layer is a **relational reconciliation audit**: it re-proves every published count/percentage from raw rows and enforces referential integrity across registry, graph, matrix, gap register, academy catalogs and both Omega manifests.
- On-disk re-verification of evidence paths remains the job of `Scripts/build_universal_estate.py` (JSON audit). This SQL audit does not re-read the filesystem.
- `PRODUCTION_VERIFIED` is asserted at **0 by policy** — external sign-off is required before any unit may claim it.
- Postgres: apply `estate/sql/schema.sql`, then load tables (`--postgres-dsn`) and run `estate/sql/audit_queries.sql`.
