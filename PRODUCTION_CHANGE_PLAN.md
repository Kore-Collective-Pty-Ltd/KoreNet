# Production change plan — not deployment authorization

## Current disposition

Source baseline: `49945da42edd1cc798387a151576427cae3fa4a1`. Worktree: `C:/Users/BryanMaiden/settlement-lifecycle-remediation`. Branch: `fix/settlement-lifecycle-evidence-remediation`.

FIXED / TESTED applies to the scoped restore, gateway, callback, shared authority/acceptance/transport, removal of callback-generated accounting references, RTN/QGM retry propagation and receipt-backed ledger-sync changes described in the reports. The last rebuilt selected C# run passed **207 tests**; C# was unchanged in the latest batch. The latest full selected PCF unit suite plus gateway regressions passed **438**, with **28 SQL cases deliberately deselected**, not passed. Identifier-correlation and evidence-notification retry defects are repaired. PCF now has a SQL-state-backed outbox implementation with versioned claims, persisted backoff, dead-letter records and a startup/shutdown recovery worker. The new finite `LEDGER_OUTBOX` application-schema migration is prepared, not executed. Apply it after the existing operational-state domain migration through the approved release process before deploying this code; the application deliberately fails startup when its required schema cannot be verified. No RBAC/grant or agent-governance changes are included. Ingest now journals canonical evidence in a write-ahead `LEDGER_INBOX` before evidence writes, reusing the durable queue engine and recovering failed processing without provider redelivery; incomplete work returns HTTP202. The prepared inbox-domain migration must follow the outbox migration. This is recoverable processing across separate commits, not one cross-store transaction. Whole-run reconciliation notifications now use a frozen recovery manifest in that inbox; full item/policy identities, authenticated actors and canonical-evidence authority boundaries are covered by local tests. Production balance comparisons now use a durable SQL observation cursor and per-event immutable comparison history in the same existing versioned transaction, with historical operation lookup, CAS ordering and inbox/outbox recovery. The seventh finite application domain requires the prepared, unapplied `20261224_ledger_state_observations.sql` migration after inbox. Observations are labelled DURABLE_OBSERVATION_ORDER, not bank chronology or inferred financial flows. Real SQL schema/locking/deadlock/process-restart and broker verification remain outstanding; do not claim deployment, one cross-store transaction or physical runtime verification. The full repository campaign and broader remediation are not complete.

No commit, merge, push, rollout, payment replay, production ledger update or historical flag repair is implied. Deployment requires the owner's existing approval/control process; building this code adds no new AI governance gate and changes none of the owner's controls.

## Before integration

1. Complete the architecture/caller inventory and downstream accounting/finality receipt review. Finish durable asynchronous processing and restart/concurrency verification.
2. Review the 47 regenerated dependency locks against existing declarations and security policy. Do not broaden refresh scope or suppress assembly conflicts to obtain green output.
3. Review the complete 22-file feature delta, particularly operator settlement-ingest persistence, authority labels, history/economics preservation, concurrency and failed saves.
4. Use the verified canonical GitHub main lineage. The legacy local-main and feature histories have multiple merge bases; the owner-directed approach is selective, provenance-checked content porting, not a giant history merge.
5. Preserve the dirty `KoreNet-src` and `kn-m02-fanout-retire` worktrees. Do not reset, stash, switch, overwrite or stage their unrelated changes. Rehearse integration only in isolation.
6. Review source/test changes, untracked reports/tests and Windows case-collision risks before staging. No push is authorized by preparation alone.

## Controlled environment verification

- Locked restore, production build and scoped tests; keep warnings visible.
- Full requested synthetic scenario matrix, including real database uniqueness/concurrency, process restart, durable retries, dead-letter and out-of-order handling.
- Direct backend sync HTTP mapping tests and the documented backend ledger/vault receipt contract; no production sync as a probe.
- Member corridor trust/options, certificate identity and validity, bank-role/economics mappings, body limits and callback buffering.
- Actual callback/provider authentication specification and documented status/read APIs. Do not add unsupported message types, polling endpoints or alternate payment routes.
- Broker subscription/filter configuration, shared encryption references, EventBus error delivery and Teams receipt evidence. Audit logging alone is not broker/Teams delivery.
- Versioned ISO schema/member implementation-guideline checks without transmission.

## Rollout prerequisites and execution

Pin a reviewed commit and traceable image digest from the canonical image repository. The application and worker hosts share relevant projection consumers, so both deployed source/config versions must be accounted for. Verify only configuration/reference names and public certificate metadata; do not retrieve or print secret values.

Use the existing governed deployment/runbook process and narrowly scoped health checks after the required authorization. Do not arm live execution or submit a test payment as a deployment check. Keep the owner kill-switch, existing authorization, maker-checker, institutional verification and runbook controls unchanged.

No schema migration, RBAC grant, certificate rotation, Cloudflare exception or broker infrastructure change is authorized implicitly by a passing test. Document any required infrastructure change precisely for the normal owner-controlled release workflow.

## Verification and rollback evidence

Observe application/worker health, sanitized callback processing/error rates, queue/dead-letter lag, evidence correlation, duplicate/conflict handling and ledger receipt availability. Use read-only evidence for the four historical cases. Do not replay them to prove the fix.

If verification fails, report the failing technical condition and use the approved deployment rollback procedure; never reverse a payment or modify historical accounting as an application rollback. Any database change needs its separately reviewed compatible rollback plan. No rollback was executed during this investigation.

## Outstanding production dependencies

- Deployed source/image and exact historical event/resync provenance.
- Vault-specific synchronization adapter/scope/receipts.
- Durable RTN recovery and full accounting evidence propagation.
- Member posting/account availability read evidence and institutionally valid callback settings.
- Remaining feature/main integration review and all unexecuted tests.

Status: PREPARED for continued engineering/review; AWAITING APPROVAL applies to production rollout only. External/read-surface dependencies and NOT VERIFIED areas remain explicit in the evidence reports.
