# KoreNet Universal Estate — Module Library Factory

This directory holds the canonical machine-readable estate artifacts required by
the OMEGAFINAL master implementation directive. **Everything here is generated —
do not hand-edit.** Regenerate with:

```bash
python Scripts/build_universal_estate.py
python Scripts/build_academy_question_bank.py   # question bank + mock forms
python Scripts/build_estate_audit_sql.py        # SQL audit layer
```

The builder performs a single-pass walk of the canonical repo tree, buckets every
file to an owner unit, extracts build/dependency/deployment evidence, and emits
the artifacts below. Mirror/staging trees (`.acr`, `.buildctx-*`, `.tmp-buildctx`,
`korenet-fresh`, `KoreNet_FINAL_BUILD`) are excluded from canonical counts.

## Artifacts

| File | Directive § | Contents |
|---|---|---|
| `korenet_module_registry.json` | 2 | Universal Module Registry — every unit with `KORE-MODULE-ID`, category, family, evidence-backed truth states, completion % |
| `korenet_dependency_graph.json` | 7 | Nodes + typed edges (project-reference, helm-dependency, tests, agent-references, academy-covers) |
| `kore_academy_course_catalog.json` | 9–11 | 35 course packages (7 families × 5 levels) with artifact coverage |
| `kore_academy_exam_catalog.json` | 13 | Mock-exam artifacts per course |
| `kore_academy_certification_catalog.json` | 12 | Certification tracks incl. Master Architect capstones |
| `kore_academy_certification_graph.json` | 10 | Certification pathway DAG — `requires` ladder edges per family + `requires_any` capstone admission edges (deps as data, not UI logic) |
| `kore_academy_question_bank.json` | 12 | Generated question bank — 75/course, ≥100/domain, fingerprint-deduped, tagged by family/level/type/competency; all items `GENERATED_NEEDS_REVIEW` |
| `kore_academy_mock_exam_forms.json` | 13 | Mock-exam form specs — diagnostic + 3 mocks + timed simulation per certification, with pool filter, pass mark, time limit, attempt policy, seed |
| `omega_full_capability_manifest.json` | 16 | OmegaFull — full functional estate index |
| `omega_final_convergence_manifest.json` | 17–18 | OmegaFinal — convergence mechanism per unit (runtime vs indexed-only) |
| `master_quantum_sovereign_global_audit.json` | 19 | Independent re-verification of every evidence path on disk |
| `master_quantum_sovereign_global_audit_sql.json` | 19 | SQL re-verification: every published figure recomputed from raw relational rows |
| `sql/estate_audit.db` | — | SQLite database of the full estate (modules, states, evidence, edges, matrix, gaps, catalogs, cert pathway graph, Omega manifests) |
| `sql/schema.sql` | — | Postgres-compatible DDL (`estate_audit` schema) for production loading |
| `sql/audit_queries.sql` | — | The complete master audit expressed in portable SQL (runs verbatim on SQLite and Postgres) |
| `ESTATE_SQL_AUDIT_REPORT.md` | — | Human-readable SQL reconciliation report |
| `module_completion_matrix.json` / `.csv` | 21 | Per-module boolean matrix + aggregate coverage |
| `estate_gap_register.json` | 22 | Auto-generated remediation items (missing tests/docs/deploy/audit...) |
| `korenet_universal_estate_manifest.json` | 36 | Top-level roll-up of the entire estate |
| `ESTATE_RECONCILIATION_REPORT.md` | — | Human-readable discovery & reconciliation report |

## Truth-state policy (directive §20/§32)

States are **earned by evidence, never asserted**:

- `SOURCE_VERIFIED` — source files exist under the unit's path
- `SYNTAX_VERIFIED` — every Python file in the unit passes `compile()`
  (50-worker parallel check; failures land in the gap register as
  `syntax-error`, severity critical)
- `BUILDABLE` — a build manifest exists (`.csproj`, `requirements.txt`, `package.json`, `Chart.yaml`...)
- `DEPLOY_CONFIG_PRESENT` — Dockerfile / k8s.yaml / Chart.yaml / ingress exists
- `DEPLOYED` — **only** on a normalized-name match in
  `config/fleet/omegafinal-observed-software-inventory.v1.json` (a read-only
  `kubectl` snapshot; its capture time is the file's `capturedAtUtc`). Stale snapshots must be refreshed
  via `Scripts/generate_omegafinal_software_inventory.py`.
- `READY_REPLICAS_OBSERVED` — a matched workload shows all desired replicas ready
- `CONNECTED` / `OBSERVABLE` / `SECURED` — package-level signals in build
  manifests (ServiceBus/Grpc/FastAPI, OpenTelemetry/health, KeyVault/JWT/mTLS)
- `TEST_ARTIFACTS_PRESENT` — test project or `tests/` exists. **This does not
  mean tests pass** — pass/fail requires CI evidence (separate gate).
- `ACADEMY_COVERED` / `CERTIFICATION_COVERED` — mapped to an existing Kore
  Academy course family that ships a mock-exam artifact; evidence records
  `keyword` vs `category-default` mapping (a curriculum home, not a claim of
  dedicated per-module courseware)
- `AUDIT_INDEXED` — path appears in `OMEGAFINAL-LIBRARY` catalogs (required
  for structural kinds: module, service-app, fleet-agent, helm-chart,
  runbook, infrastructure-package)
- `AUDIT_EXISTENCE_VERIFIED` — the Master Audit independently re-verified the
  unit's path and evidence on disk (sufficient audit level for file-level units)
- `DOCUMENTED` — authored docs, **or** a generated module card in
  `estate/module_docs/` (evidence records which; cards are labelled GENERATED)
- `OMEGA_FULL` — always true post-registration (OmegaFull = full estate index)
- `OMEGA_FINAL` — all units carry a convergence mechanism; knowledge/evidence
  units are `indexed-only`, never runtime-orchestrated
- `PRODUCTION_VERIFIED` — **0 by policy**. Requires external verification
  sign-off; no unit may mark itself complete on metadata alone.

## Unit kinds

`module` (top-level code dirs incl. `*.Module`, `KoreNet.*`), `service-app`
(`services/*`), `python-component` (each `korenet_infrastructure/**/*.py` —
the ~5,775 granular connectors/registries/services), `fleet-agent`
(`.github/agents`), `agent-skill`, `academy-course`, `helm-chart`, `runbook`,
`infrastructure-package`, `test-project`, `platform-config`, `utility-script`
(loose repo-root scripts), `artifact-bundle` (timestamped evidence/output
directories — catalogued as evidence, not capabilities).

## Relationship to OMEGAFINAL-LIBRARY

`OMEGAFINAL-LIBRARY/` catalogs the estate by *artifact domain* (runbooks,
triggers, contracts, MCP tools...). This registry catalogs it by *capability
unit*. The builder cross-references the Library index for `AUDIT_INDEXED`
evidence. Re-run both pipelines periodically; wiring the scan into CI is an
open gap-register item.
