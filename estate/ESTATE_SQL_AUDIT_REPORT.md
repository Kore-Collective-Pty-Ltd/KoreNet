# Estate SQL Audit — OMEGAFINAL / OMEGAFULL Master Quantum Sovereign Global Audit

- Generated: `2026-10-04T23:42:19.230347+00:00`
- Engine: `sqlite 3.49.1`
- Database: `estate\sql\estate_audit.db`
- Verdict: **PASS** (57/67 checks passed, 10 informational)

| Check | Metric | Expected | Observed | Status |
|---|---|---|---|---|
| `load.modules` | modules loaded | 10778 | 10778 | PASS |
| `load.states` | state rows loaded | 124558 | 124558 | PASS |
| `load.edges` | dependency edges loaded | 25436 | 25436 | PASS |
| `load.matrix` | completion matrix rows loaded | 10778 | 10778 | PASS |
| `load.gaps` | gap register rows loaded | 176 | 176 | PASS |
| `load.courses` | academy courses loaded | 37 | 37 | PASS |
| `load.exams` | academy exams loaded | 37 | 37 | PASS |
| `load.certifications` | certification tracks loaded | 37 | 37 | PASS |
| `load.omegafull` | omega_full capabilities loaded | 10778 | 10778 | PASS |
| `load.omegafinal` | omega_final convergence rows loaded | 10778 | 10778 | PASS |
| `audit.existence.verified` | AUDIT_EXISTENCE_VERIFIED | 10778 | 10778 | PASS |
| `audit.source.verified` | SOURCE_VERIFIED | 10555 | 10555 | PASS |
| `audit.deploy.config` | DEPLOY_CONFIG_PRESENT | 487 | 487 | PASS |
| `audit.deploy.observed` | DEPLOYED (k8s snapshot) | 432 | 432 | PASS |
| `audit.deploy.ready` | READY_REPLICAS_OBSERVED | 0 | 0 | PASS |
| `audit.integration.connected` | CONNECTED | 1031 | 1031 | PASS |
| `audit.security.secured` | SECURED | 1339 | 1339 | PASS |
| `audit.testing.artifacts` | TEST_ARTIFACTS_PRESENT | 504 | 504 | PASS |
| `audit.build.buildable` | BUILDABLE | 503 | 503 | PASS |
| `audit.build.syntax` | SYNTAX_VERIFIED | 10538 | 10538 | PASS |
| `audit.docs.documented` | DOCUMENTED | 10778 | 10778 | PASS |
| `audit.academy.covered` | ACADEMY_COVERED | 10778 | 10778 | PASS |
| `audit.certification.covered` | CERTIFICATION_COVERED | 10778 | 10778 | PASS |
| `audit.omegafull` | OMEGA_FULL | 10778 | 10778 | PASS |
| `audit.omegafinal` | OMEGA_FINAL | 10778 | 10778 | PASS |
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
| `coverage.tests` | test coverage % | 4.7 | 4.7 | PASS |
| `coverage.deployed` | deployed-observed coverage % | 4.0 | 4.0 | PASS |
| `coverage.audit_indexed` | audit-indexed coverage % | 8.1 | 8.1 | PASS |
| `matrix.fully_complete` | modules completion_pct >= 100 | 10616 | 10616 | PASS |
| `matrix.partial` | modules 0 < completion_pct < 100 | 162 | 162 | PASS |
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
| `convergence.deployed` | convergence deployed flag | 432 | 432 | PASS |
| `convergence.runtime` | runtime-orchestrated units | 6349 | 6349 | PASS |
| `convergence.indexed_only` | indexed-only units | 4429 | 4429 | PASS |
| `convergence.unclassified` | units neither runtime nor indexed-only | 0 | 0 | PASS |
| `convergence.total_disjoint` | runtime + indexed + unclassified vs total | 10778 | 10778 | PASS |
| `wiring.runtime_integrated` | runtime-integrated wired units (importable via hosts) | — | 5737 | INFO |
| `fanout.modules_with_edges` | modules incident to >=1 dependency edge (info) | — | 4475 | INFO |
| `fanout.cross_integrated` | modules cross-integrated via >=2 edge types (info) | — | 208 | INFO |
| `fanout.edgeless_runtime` | runtime-class units with no fan-out edges (info) | — | 2017 | INFO |
| `validated.wired_units` | runtime-integrated units with no validation state at all | 0 | 0 | PASS |
| `validated.wired_source` | wired non-code file-units w/o SOURCE_VERIFIED (info) | — | 11 | INFO |
| `validated.wired_syntax` | runtime-integrated units missing SYNTAX_VERIFIED (info) | — | 0 | INFO |
| `monitored.observable_runtime` | runtime-class units carrying OBSERVABLE (info) | — | 1037 | INFO |
| `monitored.deployed_ready_gap` | DEPLOYED units lacking READY_REPLICAS_OBSERVED (info) | — | 432 | INFO |
| `info.gaps_on_complete` | gap rows on completion_pct>=100 modules (info) | — | 0 | INFO |

## Notes

- The SQL layer is a **relational reconciliation audit**: it re-proves every published count/percentage from raw rows and enforces referential integrity across registry, graph, matrix, gap register, academy catalogs and both Omega manifests.
- On-disk re-verification of evidence paths remains the job of `Scripts/build_universal_estate.py` (JSON audit). This SQL audit does not re-read the filesystem.
- `PRODUCTION_VERIFIED` is asserted at **0 by policy** — external sign-off is required before any unit may claim it.
- Postgres: apply `estate/sql/schema.sql`, then load tables (`--postgres-dsn`) and run `estate/sql/audit_queries.sql`.
