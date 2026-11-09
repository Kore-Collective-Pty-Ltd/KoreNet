# Estate SQL Audit — OMEGAFINAL / OMEGAFULL Master Quantum Sovereign Global Audit

- Generated: `2026-10-07T11:14:14.551007+00:00`
- Engine: `sqlite 3.49.1`
- Database: `estate\sql\estate_audit.db`
- Verdict: **PASS** (79/95 checks passed, 16 informational)

| Check | Metric | Expected | Observed | Status |
|---|---|---|---|---|
| `load.modules` | modules loaded | 10790 | 10790 | PASS |
| `load.states` | state rows loaded | 125190 | 125190 | PASS |
| `load.edges` | dependency edges loaded | 25454 | 25454 | PASS |
| `load.matrix` | completion matrix rows loaded | 10790 | 10790 | PASS |
| `load.gaps` | gap register rows loaded | 162 | 162 | PASS |
| `load.courses` | academy courses loaded | 37 | 37 | PASS |
| `load.exams` | academy exams loaded | 37 | 37 | PASS |
| `load.certifications` | certification tracks loaded | 37 | 37 | PASS |
| `load.cert_edges` | certification graph edges loaded | 36 | 36 | PASS |
| `load.questions` | question-bank items loaded | 2775 | 2775 | PASS |
| `load.mock_forms` | mock-exam form specs loaded | 185 | 185 | PASS |
| `load.omegafull` | omega_full capabilities loaded | 10790 | 10790 | PASS |
| `load.omegafinal` | omega_final convergence rows loaded | 10790 | 10790 | PASS |
| `audit.existence.verified` | AUDIT_EXISTENCE_VERIFIED | 10790 | 10790 | PASS |
| `audit.source.verified` | SOURCE_VERIFIED | 10565 | 10565 | PASS |
| `audit.deploy.config` | DEPLOY_CONFIG_PRESENT | 490 | 490 | PASS |
| `audit.deploy.observed` | DEPLOYED (k8s snapshot) | 448 | 448 | PASS |
| `audit.deploy.ready` | READY_REPLICAS_OBSERVED | 442 | 442 | PASS |
| `audit.integration.connected` | CONNECTED | 1039 | 1039 | PASS |
| `audit.security.secured` | SECURED | 1356 | 1356 | PASS |
| `audit.testing.artifacts` | TEST_ARTIFACTS_PRESENT | 506 | 506 | PASS |
| `audit.build.buildable` | BUILDABLE | 505 | 505 | PASS |
| `audit.build.syntax` | SYNTAX_VERIFIED | 10548 | 10548 | PASS |
| `audit.docs.documented` | DOCUMENTED | 10788 | 10788 | PASS |
| `audit.academy.covered` | ACADEMY_COVERED | 10790 | 10790 | PASS |
| `audit.certification.covered` | CERTIFICATION_COVERED | 10790 | 10790 | PASS |
| `audit.omegafull` | OMEGA_FULL | 10790 | 10790 | PASS |
| `audit.omegafinal` | OMEGA_FINAL | 10790 | 10790 | PASS |
| `audit.production_verified` | PRODUCTION_VERIFIED (policy: 0) | 0 | 0 | PASS |
| `dim.kind.mismatch` | byKind distribution mismatches | 0 | 0 | PASS |
| `dim.category.mismatch` | byCategory distribution mismatches | 0 | 0 | PASS |
| `dim.family.mismatch` | byFamily distribution mismatches | 0 | 0 | PASS |
| `dim.edge_rel.mismatch` | edge-type distribution mismatches | 0 | 0 | PASS |
| `dim.mechanism.mismatch` | omegaFinal mechanism mismatches | 0 | 0 | PASS |
| `dim.gap_severity.mismatch` | gap severity mismatches | 0 | 0 | PASS |
| `dim.gap_type.mismatch` | gap type mismatches | 0 | 0 | PASS |
| `dim.cert_rel.mismatch` | cert-edge rel distribution mismatches | 0 | 0 | PASS |
| `coverage.documentation` | documentation coverage % | 100.0 | 100.0 | PASS |
| `coverage.academy` | academy coverage % | 100.0 | 100.0 | PASS |
| `coverage.tests` | test coverage % | 4.7 | 4.7 | PASS |
| `coverage.deployed` | deployed-observed coverage % | 4.2 | 4.2 | PASS |
| `coverage.audit_indexed` | audit-indexed coverage % | 8.2 | 8.2 | PASS |
| `matrix.fully_complete` | modules completion_pct >= 100 | 10639 | 10639 | PASS |
| `matrix.partial` | modules 0 < completion_pct < 100 | 151 | 151 | PASS |
| `matrix.avg_completion` | average completion % | 99.9 | 99.9 | PASS |
| `matrix.audit_equals_indexed` | matrix.audit=1 minus AUDIT_INDEXED states | 0 | 0 | PASS |
| `integrity.edges_dangling` | edges referencing unknown modules | 0 | 0 | PASS |
| `integrity.modules_no_states` | modules with zero truth-states | 0 | 0 | PASS |
| `integrity.omegafull_orphans` | omega_full rows without a module | 0 | 0 | PASS |
| `integrity.modules_missing_omegafull` | modules missing from omega_full | 0 | 0 | PASS |
| `integrity.certs_missing_course` | certifications whose course_id is unknown | 0 | 0 | PASS |
| `integrity.certs_missing_exam` | certifications whose exam_id is unknown | 0 | 0 | PASS |
| `integrity.capstone_pending` | capstone certifications awaiting course/exam content (info) | — | 0 | INFO |
| `integrity.exams_orphan_course` | exams pointing at unknown course | 0 | 0 | PASS |
| `integrity.courses_artifact_gaps` | course packages with a missing artefact | 0 | 0 | PASS |
| `integrity.convergence_no_mechanism` | convergence rows without a mechanism | 0 | 0 | PASS |
| `certgraph.dangling` | cert edges referencing unknown certifications | 0 | 0 | PASS |
| `certgraph.isolated` | certifications with no prerequisite edge at all | 0 | 0 | PASS |
| `certgraph.roots` | root certifications (no inbound edge; foundations) | 7 | 7 | PASS |
| `certgraph.non_root_orphan` | non-foundation certs lacking a prerequisite | 0 | 0 | PASS |
| `certgraph.capstone_gate` | requires_any edges into KCERT-MASTER-ARCHITECT | 7 | 7 | PASS |
| `certgraph.requires_any_targets` | distinct requires_any targets (capstones only) | 1 | 1 | PASS |
| `certgraph.self_loops` | cert edges from a cert to itself | 0 | 0 | PASS |
| `certgraph.cycle` | walks reaching depth cap => cycle present | 0 | 0 | PASS |
| `certgraph.longest_path` | longest prerequisite chain (edges, info) | — | 5 | INFO |
| `qbank.per_course_floor` | courses below the 50-question floor | 0 | 0 | PASS |
| `qbank.family_floor` | certification domains below the 100-question floor | 0 | 0 | PASS |
| `qbank.duplicate_fingerprints` | duplicate question fingerprints (semantic dup guard) | 0 | 0 | PASS |
| `qbank.dangling_course` | questions referencing unknown courses | 0 | 0 | PASS |
| `qbank.missing_tags` | questions missing competency/objective tagging | 0 | 0 | PASS |
| `qbank.type_diversity` | courses with fewer than 3 question types | 0 | 0 | PASS |
| `qbank.uncurated` | questions awaiting curation review (info) | — | 2775 | INFO |
| `qbank.exam_eligible` | exam-eligible (curated-approved) questions (info) | — | 0 | INFO |
| `curation.unauthorized_eligible` | exam-eligible questions lacking a matching approved ledger fingerprint | 0 | 0 | PASS |
| `curation.stale` | questions whose approval fingerprint no longer matches (info) | — | 0 | INFO |
| `qbank.signature_collisions` | per-course template-signature collisions (semantic dup surface, info) | — | 0 | INFO |
| `forms.per_cert` | certifications without exactly 5 exam forms | 0 | 0 | PASS |
| `forms.dangling_cert` | forms referencing unknown certifications | 0 | 0 | PASS |
| `forms.pool_insufficient` | forms whose questionCount exceeds the tagged pool | 0 | 0 | PASS |
| `forms.max_pool_utilization` | highest pool draw ratio % (exposure protection, info) | — | 66.7 | INFO |
| `convergence.deployed` | convergence deployed flag | 448 | 448 | PASS |
| `convergence.runtime` | runtime-orchestrated units | 6362 | 6362 | PASS |
| `convergence.indexed_only` | indexed-only units | 4428 | 4428 | PASS |
| `convergence.unclassified` | units neither runtime nor indexed-only | 0 | 0 | PASS |
| `convergence.total_disjoint` | runtime + indexed + unclassified vs total | 10790 | 10790 | PASS |
| `wiring.runtime_integrated` | runtime-integrated wired units (importable via hosts) | — | 5739 | INFO |
| `fanout.modules_with_edges` | modules incident to >=1 dependency edge (info) | — | 4478 | INFO |
| `fanout.cross_integrated` | modules cross-integrated via >=2 edge types (info) | — | 208 | INFO |
| `fanout.edgeless_runtime` | runtime-class units with no fan-out edges (info) | — | 2025 | INFO |
| `validated.wired_units` | runtime-integrated units with no validation state at all | 0 | 0 | PASS |
| `validated.wired_source` | wired non-code file-units w/o SOURCE_VERIFIED (info) | — | 11 | INFO |
| `validated.wired_syntax` | runtime-integrated units missing SYNTAX_VERIFIED (info) | — | 0 | INFO |
| `monitored.observable_runtime` | runtime-class units carrying OBSERVABLE (info) | — | 1053 | INFO |
| `monitored.deployed_ready_gap` | DEPLOYED units lacking READY_REPLICAS_OBSERVED (info) | — | 6 | INFO |
| `info.gaps_on_complete` | gap rows on completion_pct>=100 modules (info) | — | 0 | INFO |

## Notes

- The SQL layer is a **relational reconciliation audit**: it re-proves every published count/percentage from raw rows and enforces referential integrity across registry, graph, matrix, gap register, academy catalogs and both Omega manifests.
- On-disk re-verification of evidence paths remains the job of `Scripts/build_universal_estate.py` (JSON audit). This SQL audit does not re-read the filesystem.
- `PRODUCTION_VERIFIED` is asserted at **0 by policy** — external sign-off is required before any unit may claim it.
- Postgres: apply `estate/sql/schema.sql`, then load tables (`--postgres-dsn`) and run `estate/sql/audit_queries.sql`.
