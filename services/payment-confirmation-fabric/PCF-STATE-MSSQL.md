# PCF Operational State MSSQL Handoff

CorrelationId: e6d7a352-4977-4d63-a8c3-260f42e6600e

## Ownership And Reuse

Existing MSSQL evidence and ledger adapters are reused unchanged. The operational
state adapter reuses the existing MSSQL connection normalizer, but requires its
own `PCF_STATE_SQL_WRITER_CONNECTION_STRING`, `PCF_STATE_TENANT_ID` and expected
database configuration (`PCF_STATE_SQL_DATABASE`). It never reuses the read-only
evidence connection for writes. Credentials and permissions are not provisioned.

`state_mssql.py` owns tenant-scoped TRANSACTION_TWIN and CASE_STATE projections.
Twins persist existing convergence results, never invented finality. Case state
retains forward-only transitions and original IDs for imported records; a new
case receives a tenant/payment-scoped ID only when no case exists.
Snapshots and immutable revision history commit together. Expected versions,
unique operation IDs, exact payload hashes and tenant predicates guard writes.

Concurrent work added state readiness/database identity and read-integrity checks;
those changes were preserved, not overwritten. Existing ledger/auth/event gates
are unchanged. Memory case storage requires the explicit isolated-test flag
`PCF_STATE_TEST_MODE=true`; it is not valid production configuration.

## Migration And Recovery

`pcf/migrations/20261012_operational_state_v1.sql` is an idempotent versioned schema
artifact, not an applied migration. Obtain an approved quiesced source export of
transaction twins, case IDs, protected entities, evidence links, histories and
escalations. Import the original documents and revision lineage explicitly;
no automatic in-process seeding or importer is provided.

`state_recovery.reconcile` compares supplied source records against stored
documents and reports missing/extra/changed IDs without financial rounding.
`state_recovery.rollback` writes a prior snapshot as a new expected-version
revision with a new operation/correlation ID; history is not deleted.
These are operational-state helpers, not approval or financial execution paths.

Disposable SQL tests must prove schema execution, real contention, recovery,
permissions and backup/restore before any governed production provisioning.
No production data, deployment or authority declaration was changed.

## Isolated Verification

Run from `services/payment-confirmation-fabric`:

```powershell
python -m pytest tests/test_state_recovery.py tests/test_state_mssql.py -o addopts='' -q -rs
```

Measured adapter/recovery run: 20 passed, 4 skipped. Skips require explicitly
configured disposable SQL Server state storage. Adjacent assurance/ledger suites
also passed in explicit case test mode. No event or financial instruction was sent.