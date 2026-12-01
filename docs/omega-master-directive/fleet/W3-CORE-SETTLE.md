# W3-CORE-SETTLE — Core Settlement Truth Remediation

**Scope:** `agents/orchestrator.py` → `core/settlement/engine.py` →
`core/ledger/engine.py` → `korenet-settlement-events`.
**Audit refs:** `BYPASS-AUDIT.md` H3 (:88) + L2 (:274); `IDEMP-FENCING.md`.
**Status:** remediated. Signatures used by `agents/orchestrator.py`
(`SettlementEngine(event_bus, ledger)`, `SettlementRequest`,
`SettlementResult.status/.accepted/.ledger_entry_id`) are unchanged — all new
constructor args and result fields are keyword-only / defaulted.

## What was wrong

- `SettlementEngine.process` posted to an **in-memory** `LedgerEngine` and
  emitted `status="SETTLED"` / `"SHADOW_SETTLED"` to
  `korenet-settlement-events`. A restart lost balances *and* the idempotency
  index → double-execution possible.
- No dedupe on payment identity, no evidence class on the emitted event, and
  an internal ledger flip was reported with a finality-sounding status.

## Changes

### `core/settlement/store.py` (new)

Durable JSONL primitives under a configurable data dir:

- `SettlementLog` — append-only fsynced `settlement_log.jsonl` with three
  record types: `outcome` (terminal result per dedupe key, recorded for both
  success and rejection), `ledger_commit` (full account snapshot + entry +
  idempotency key — the replay unit), and `fact_record` (payment-truth fact
  replay). `refresh()` incrementally folds peer-process appends.
- `JsonlMap` — `MutableMapping` JSONL store used as the `AtomicLegLedger`
  backing store (leg state survives restart).
- `snapshot_ledger_accounts` / `apply_ledger_commit` / `serialise_entry` —
  ledger (de)serialisation; commit replay is idempotent by `entry_id`.

### `core/settlement/engine.py` (rewritten internals)

- **Durability:** `__init__` resolves `data_dir` from
  `KORENET_SETTLEMENT_DATA_DIR` → ctor arg → `<tempdir>/korenet-settlement`.
  On construction and on every `process()` (under lock) it replays
  `ledger_commit` records into the passed `LedgerEngine`, restoring balances,
  entries and the idempotency index. Dedupe uses
  `payment_truth.PaymentDedupe` + `JsonlDedupeStore`; facts/legs/decisions
  use `FactLedger`, `AtomicLegLedger(JsonlMap)`, `OutcomeDecisionLog`.
- **Idempotency:** instruction hash = `payment_truth.instruction_digest` over
  `{runbook_id, source, destination, amount, reference, shadow_mode,
  metadata}` keyed on `payment_id = correlation_id`.
  - First sight → execute, commit outcome.
  - Repeat → return the **original** recorded outcome with
    `duplicate=True` (ops event `settlement.dedupe / DUPLICATE_SUPPRESSED`).
  - Same payment_id + different instruction → `DedupeConflict` → `REJECTED`,
    never resubmitted.
  - Dedupe record with **no committed outcome** (crash mid-flight) →
    `INDETERMINATE`, fail closed, no auto-resubmit.
  - Rejected first attempts also record their outcome, so a legitimate retry
    returns the recorded `REJECTED` rather than a misleading `INDETERMINATE`.
- **Truth classification:** emitted status is now `POSTED_INTERNAL` /
  `SHADOW_POSTED_INTERNAL` — **never `SETTLED`**. Event payload carries
  `evidenceClass: destination_posting`, `truthClass:
  internal_ledger_posting`, `beneficiaryCredit: false`, `endToEnd: false`,
  `fencingEpoch`. A `FactLedger` `DESTINATION_POSTING` fact (evidence_ref =
  ledger entry id, `authenticated=false`), an `internal_ledger_posting` leg
  (SUBMITTED→SETTLED with entry-id evidence), and an
  `OutcomeDecisionLog` `accept_for_purpose` record
  (`next_authorised_action=await_counterparty_beneficiary_credit_evidence`)
  are written per settlement. `BENEFICIARY_CREDIT`/`END_TO_END` remain
  unreachable from this path — they require counterparty-authenticated
  evidence an internal posting cannot produce.
- **Fencing:** a `fencing.LeaderElector` must hold the
  `korenet-settlement-engine` lease (file-backed under `<data_dir>/leases`,
  ttl 30s) **before any state mutation**; `require_leader()` failure →
  `REJECTED` (fail closed). The epoch is stamped into ledger-entry metadata
  and the emitted event. Multi-replica deployments should inject a
  `SqlLeaseStore`-backed elector (same data-dir contract) — the file lease
  already gives correct single-writer fencing whenever replicas share the
  data volume.
- **Fail-closed edges:** durable-commit failure after a successful post →
  outcome recorded `INDETERMINATE`, caller gets `REJECTED` with an explicit
  "manual reconciliation required" reason — never a silent success.

## Verification

- `python -m py_compile core/settlement/engine.py core/settlement/store.py
  agents/orchestrator.py` — clean.
- `tests/test_core_settlement_truth.py` — **9/9 pass**:
  restart durability (balances/entries/entry-id preserved; new payments post
  against durable balances), duplicate dedupe (same + post-restart, mutated
  instruction conflict, recorded-rejection replay, crash-without-outcome →
  `INDETERMINATE` with zero postings), and truth classification (status never
  `SETTLED`, `beneficiaryCredit=false`, `FactLedger` holds only
  `destination_posting`, `beneficiary_credited()==False`).

## Residual notes / follow-ups

- `agents/orchestrator.py` needed **no changes** — it consumes
  `settlement_result.status`, which now truthfully reports
  `POSTED_INTERNAL`; downstream consumers keying on the literal `"SETTLED"`
  should be reviewed (that is the intended reclassification).
- `core/ledger/engine.py` remains in-memory by design; durability is owned
  by the settlement commit log which replays into it. Direct users of
  `LedgerEngine` outside `SettlementEngine` do not get durability.
- `JsonlDedupeStore`/`SettlementLog` have no cross-process mutex; correctness
  under multi-replica relies on the fencing lease (single writer). Two
  `SettlementEngine` instances in the **same process** share a holder
  identity — supported for tests via shared `data_dir`, but production
  replicas must have distinct holder identities (they do: pid+hostname).
- Fact/leg/decision event sinks publish to `korenet-ops-events` and swallow
  publish failures — observability never breaks settlement truth.
