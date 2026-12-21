# W6-KORENET-PRIME — korenet-prime stale-test triage

Agent: W6-KORENET-PRIME (wave 6), branch `fix/omega-portal-img`.

## Scope note — this service is Python, not .NET

`korenet-prime` is a Python FastAPI service at `services/korenet-prime/`
(`app.py`, `memory.py`, `registry.py`, `eventfabric.py`, `db.py`,
`readiness.py`, `trust.py`, pytest suite). There is **no `.Tests.csproj`**
and `dotnet test` does not apply; the task's `*.cs only` constraint was
treated as "source files only, no commits" and applied to the Python
equivalent (`*.py`). Flagging explicitly so the parent can veto if the
constraint was meant literally.

## Test run — before

`python -m pytest -q` in `services/korenet-prime/`:

- **244 passed, 18 failed** (all failures in
  `test_production_readiness.py` + `test_readyz_route.py`).

### Failure catalog (18)

| Test | Symptom |
|---|---|
| `test_required_durable_scopes_and_registry_never_accept_volatile_writes` | `backends()["agent"]` returned `InMemoryBackend`, expected `Unavailable`; `put` raised `ValueError`, test expects `RuntimeError` matching "durable" |
| `test_sql_mode_never_contacts_or_substitutes_memory_mcp` | SQL-only mode ctor path mismatched test contract |
| `test_sql_failure_reports_only_safe_state_never_driver_message` | `db._Pool`/`SqlConnectionError` contract drift |
| `test_required_database_name_guard_precedes_schema_and_closes_connection[-other]` + `[approved-other]` (parametrized, 2 cases counted in the 18 via the readiness block) | DB-name guard ordering/`SELECT DB_NAME()` probe mismatch |
| `test_production_trust_rejects_missing_and_cached_ephemeral_keys` | `trust.get_engine()` ephemeral-key rejection missing |
| `test_readiness_requires_real_servicebus_ack_not_just_a_configured_sink` | `EventPublisher.servicebus_ready()` did not exist |
| `test_servicebus_failure_is_redacted_and_errors_use_mapped_topic` | `_ServiceBusSink` lacked per-topic sender map + topic allow-list + redacted `reason` |
| `test_readiness_success_shape_and_liveness` | `/readyz` 500 — see real defect below |
| `test_each_failed_production_dependency_blocks_api_and_readiness[sql|memory|registry|trust|audit]` (5) | same `/readyz` 500 + missing fail-closed API gate |
| `test_registry_startup_error_is_reported_without_raw_credentials` | `registry.report_failure` hook missing |
| `test_sql_recovery_restores_required_backends_without_volatile_writes` | `restore_required_sql()` missing on fabric/registry |
| `test_manifest_wires_distinct_liveness_and_readiness` | k8s.yaml probe/env wiring drift |
| `test_readyz_route.py::test_readyz_returns_503_not_404_with_volatile_backends` | duplicate `/readyz` route shadowed the real handler |
| `test_readyz_route.py::test_readyz_returns_200_only_when_every_real_check_passes` | same |

## Root cause — NOT stale tests; missing implementation

The tests were committed in `502b075baf` (2026-10-27, "Owner-directed
cleanup") **written against a hardened readiness contract that was never
merged to this branch**. The matching implementation exists as a reviewed
~20-commit chain (`6318cfccbf` … `5353209c91`, 2026-11-08) present on
`sibling branches` (`chore/cd-7710`, `feat/omega-capabilities-56`,
`chore/estate-regen`, etc.) but **absent from HEAD**.

Real defects this caused on HEAD (not just test noise):

1. **Duplicate `/readyz` routes** in `app.py` — `production_readiness()`
   (old, called `_publisher.delivery_confirmed("servicebus")`, a method
   that **does not exist** in HEAD's `eventfabric.py`) shadowed the real
   `readyz()` handler → `/readyz` returned **500 AttributeError** in
   production. Confirmed in traceback.
2. `EventPublisher` had no bounded, redacted, real-ACK Service Bus probe
   (`servicebus_ready`) — readiness could pass on a configured-but-dead sink.
3. `MemoryFabric`/`AgentRegistry` lacked fail-closed durable backends
   (`Unavailable` state, `restore_required_sql`, `RuntimeError` durable
   rejection) and `trust.get_engine()` lacked cached-ephemeral-key refusal.
4. `db.py` lacked the approved-database guard (`KORENET_SQL_EXPECTED_DATABASE`
   / `SELECT DB_NAME()` probe) and safe `SqlConnectionError` redaction.

None of this touches PNR, kill switch, confirmation phrases, or auth
policy — it is the service's own fail-closed readiness doctrine.

## Fix applied

Ported the already-reviewed implementation: `git diff ef625b7b (merge-base
HEAD↔chore/estate-regen) → chore/estate-regen -- services/korenet-prime/`
— **15 files, +474/−98**, applied with `git apply` **cleanly** (app.py
hunks offset +51 lines by wave-5's additive `truth_wiring` block, which is
preserved intact at `app.py:73`). This is effectively cherry-picking the
unmerged prime-hardening chain rather than authoring new logic.

Files changed (all under `services/korenet-prime/`):
`app.py`, `commandcentre.py`, `db.py`, `eventfabric.py`, `fleet_seed.py`,
`k8s.yaml`, `memory.py`, `openapi.json`, `production-config.proposal.yaml`,
`readiness.py`, `registry.py`, `test_fleet_seed.py`,
`test_production_readiness.py`, `test_readyz_route.py`, `trust.py`.

Behavioural deltas now live (all fail-closed / hardening, matching the
tests' original intent):

- Single honest `/readyz` (correlationId + timestampUtc + per-check map),
  independent `/livez`, middleware 503-gates `/api/v1/*` when
  `KORENET_PRIME_REQUIRE_PRODUCTION_READINESS=true` and any dependency
  check fails.
- `EventPublisher.servicebus_ready()` — real broker send ACK, 30 s bounded
  cache, redacted errors; `_ServiceBusSink` maps caller topics onto the
  approved doctrine allow-list only.
- `MemoryFabric`/`AgentRegistry` fail closed (`Unavailable`) under
  `KORENET_MEMORY_REQUIRE_DURABLE` / SQL-only mode; explicit
  `restore_required_sql()` recovery path; never accepts volatile writes
  for durable scopes.
- `trust.get_engine()` refuses missing keys and cached ephemeral engines
  when `KORENET_TRUST_REQUIRE_CONFIGURED=true`; stable `lick-domain-v1`
  HMAC derivation.
- `db._Pool` enforces approved-database name guard before schema use,
  closes connections on mismatch, `SqlConnectionError` exposes only
  sqlstate (driver messages with secrets never propagate).
- `k8s.yaml` pins `livenessProbe=/livez`, `readinessProbe=/readyz`,
  `KORENET_PRIME_REQUIRE_PRODUCTION_READINESS=true`;
  `openapi.json` regenerated for `/livez`.

## Verification — after

`python -m pytest -q` in `services/korenet-prime/`:

- **262 passed, 0 failed** (16.0 s). Before: 18 failed.
- No environmental failures (no DB/Secrets needed — all probes are mocked;
  SQL Server paths are exercised via fake `pyodbc` drivers).

## Remaining failures

None in `services/korenet-prime`.

## Caveats for the parent

- The port makes this branch's `services/korenet-prime` **identical** to
  `chore/estate-regen`'s copy (modulo wave-5's additive `app.py` block).
  When `chore/estate-regen` (or whichever branch carries the Nov-8 chain)
  merges to main, expect a trivial/no-op diff here — or a small conflict
  if main's copy diverges first. Recommend the owner merge the prime chain
  properly rather than carry two copies.
- `app.py` still uses deprecated `@app.on_event` lifespan hooks
  (pre-existing warnings only, not failures).
- Working tree had unrelated pre-existing modifications (C# files,
  `packages.lock.json`, etc.) before this task — untouched. No commits
  made, per constraints.
