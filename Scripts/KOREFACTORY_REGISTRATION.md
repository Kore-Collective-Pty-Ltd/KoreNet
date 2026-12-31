# KoreFactory Nexus registration review

This compiler extends the immutable reconciliation in #9974. It prepares a
delta against the existing OmegaPrime registry, not a separate registry or a
production executor. No authentication, database writes, network calls,
approvals, assignments, dispatches, or deployment happen in this script.

Run from the repository root with an immutable full Git commit:

```sh
python Scripts/korefactory_registration.py \
  --commit FULL_COMMIT_SHA \
  --requested-by REVIEWED_REQUESTER \
  --accountable-owner REVIEWED_OWNER \
  --snapshot registry-review.json
```

The normalized operator export must include exactly these fields:

- `program`: exact OmegaPrime program record or null if observed absent.
- `missions`: map of all ten fixed campaign mission IDs to exact mission
  detail records (including dependencies) or null if observed absent.
- `programMissionIds`: full membership from the existing program's mission
  list. It must agree with exact-ID observations, including no unexpected
  membership. Never fabricate nulls from an incomplete or failed read.

The existing program and mission reads are available in the internal
OmegaPrime API. The operator must use an authorized read path; this compiler
does not authenticate exports. An existing mission's identity, owner and
acceptance criteria must agree; an existing program must match and be active.
Missing dependencies on a non-PROPOSED mission are conflicts, not automatic
repairs. A conflict returns exit 2 and no candidate bundle.

The output orders absent program and mission proposals before dependency
proposals, retains matching existing missions, and attaches reconciliation,
snapshot and bundle SHA-256 digests. The digest provides deterministic
integrity checking, not a digital signature or proof of authorization.
Candidate operation bodies use the existing ProgramRequest,
MissionRegisterRequest and DependencyRequest shapes. The program API is an
upsert; its use requires a separate concurrency-safe create-only boundary
to avoid replacing an existing record. Never submit this output blindly.

Before actual registration: independently authenticate and re-read the
registry, establish the requester and owner authority, externally approve
the exact reviewed delta, and use a governed existing execution interface.
Verify persisted program, all ten missions and the dependency graph after
any approved registration. Lifecycle transitions remain separate.

## Internal create-only programme primitive

The existing OmegaPrime store and registry now provide `create_program_only`.
It is deliberately internal; no HTTP or MCP tool, caller entitlement,
execution permission, or gateway binding changed. The existing upsert route
is unchanged and must not be used for the factory create-only handoff.

The in-memory adapter uses the store lock; the Azure SQL adapter uses a
single transaction with a key-range lock, conditional insert, and durable
`prime.AuditEvents` insert. Matching or conflicting existing IDs are both
rejected without updating them. The operation requires an explicit
correlation ID and does not retry a potentially committed transaction.
An uncertain outcome requires independent program/audit reconciliation.
Broker emission after commit is not evidence of broker delivery.

The unit tests include eight concurrent in-memory contenders and controlled
SQL cursor contract tests. A real Azure SQL concurrency, rollback and
transport-loss integration test is still required in an isolated approved
staging database. Gateway wiring must independently verify requester,
resource entitlement, exact signed approval, PNR, and durable evidence;
this primitive does not authorize a call or register any factory missions.

## Fixed read-only registry observation

`Scripts/korefactory_registry_observation.py --correlation-id UUID` generates
arguments for the existing authenticated gateway `korenet.mcp_call` / SQL
`sql_query` tool. The query uses the fixed campaign ID and all ten exact
mission IDs and counts program rows, program membership, exact IDs, related
incoming/outgoing dependencies and work items in one bounded SELECT. It
never executes a query or opens a connection itself.

Use `--export PRIVATE_TOOL_RESULT.json` with the same UUID within five minutes
of reading to normalize an all-zero result. The tool validates response
shape, source provenance claims, all correlation fields, timestamp, exact
count fields, no truncation and zero values. Nonzero values require a
separate authorized detailed reconciliation. Extract only the `snapshot`
object for the registration compiler. Keep private tool-result exports
outside Git and omit principal data from shared evidence. A copied envelope
is not independent authentication or proof that its claimed SQL was run;
its output remains OPERATOR_EXPORT_UNVERIFIED and submission is false.

### Disposable SQL integration tests

The new opt-in suite exercises the real store adapter with multiple
independent SQL Server connections, duplicate rejection, single audit, and
rollback on audit-insert failure. It accepts only loopback TCP, a hard-coded
OmegaPrimeFactoryTest database, and local test credentials from environment
variables. It never uses the configured production OmegaPrime connection.
A local operator must separately prepare an empty disposable database with
the existing 110_omegaprime_mission_registry.sql schema and install pyodbc
and ODBC Driver 18; set OMEGAPRIME_LOCAL_SQL_INTEGRATION=1, optional
OMEGAPRIME_LOCAL_SQL_PORT, OMEGAPRIME_LOCAL_SQL_USER and
OMEGAPRIME_LOCAL_SQL_PASSWORD from the local test environment. From
services/omegaprime, run `python -m unittest test_program_create_only_sqlserver -v`.
Discard the disposable database after the tests. The suite is skipped by
default and does not claim Azure SQL-specific integration verification.
