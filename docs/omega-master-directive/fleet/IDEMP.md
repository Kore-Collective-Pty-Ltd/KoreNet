# IDEMP — Leader Election, Fencing, Signing Ownership & Idempotency

Fleet work item (agent: **IDEMP**, under Benjii Prime): verify and harden
leader election, quorum/fencing, signing ownership and idempotency **before**
scaled-up concurrency reaches stateful or signing workloads.

Delivered artefacts:

| Artefact | What it is |
|---|---|
| `services/shared/fencing.py` | Canonical Python primitive: `LeaderElector` over `FileLeaseStore`/`SqlLeaseStore` with a monotonic **epoch fencing token**, plus `SubmissionJournal` (file + SQL) — the dedupe/in-flight-recovery boundary for external legs. `REQUIRES_SINGLE_ACTIVE_LEADER` is the manifest annotation constant. |
| `Common.Fabric/Coordination/` | .NET mirror: `ILeaderLeaseStore`, `FileLeaderLeaseStore`, `SqlLeaderLeaseStore` (same `dbo.kore_leases` table — one leadership store for the whole fleet), `LeaderElector`, `NotLeaderException`. Builds clean (`dotnet build -c Release`, 0 errors). |
| `services/shared/test_fencing.py` | 14 pytest cases: lease contention, epoch takeover, fencing-checked renew/release, elector gating, journal dedupe/lifecycle/pending, and ambiguous-submission recovery paths. |

Lease backends are env-resolved (`fencing.elector_from_env`):
`KORENET_SQL_CONNECTION_STRING` → `SqlLeaseStore` (table `dbo.kore_leases`),
else `KORENET_LEASE_DIR` → `FileLeaseStore` (shared volume / Azure Files PVC),
else a per-process temp dir — correct for single-replica posture and keeps the
fencing code path exercised. `journal_from_env` resolves identically
(`KORENET_JOURNAL_DIR` / `dbo.kore_submission_journal`).

**Integration dependency (fleet):** multi-replica deployments MUST set
`KORENET_SQL_CONNECTION_STRING` (preferred) or a shared-volume
`KORENET_LEASE_DIR`/`KORENET_JOURNAL_DIR` before scaling. Without a shared
backend each replica leads itself — the guard is present but cross-replica
exclusion is not.

---

## Workload findings — Python services

### services/finalisation-orchestrator — SIGNER, 1 replica

- **State:** convergence loop signs Key Vault RS256 approval envelopes as the
  `convergence-executor` authority and submits runbooks / triggers cronjobs.
  Threading lock was in-process only; any second replica would sign and submit
  the same runbook calls in parallel.
- **Fix:** `fencing.LeaderElector` (`finalisation-orchestrator` lease) gates
  `run_cycle()` — inside the loop, inside `/cycle`, and immediately before the
  signing path via `_require_cycle_leadership()`; `leaderEpoch` is stamped on
  `FinCycleStarted`. Non-leader ticks log and skip. Vendored `fencing.py` added
  to the Dockerfile COPY list (isolated build context). Deploy yaml carries
  `requires: single-active-leader` annotation.
- **Blocker:** shared lease backend not yet wired in the deploy env — set
  `KORENET_SQL_CONNECTION_STRING` or `KORENET_LEASE_DIR` before scaling >1.

### services/shared/escrow_settlement_submitter.py — VALUE-MOVING SIGNER

- **State:** `submit_settlement_confirmation` signs a KoreEscrow
  `confirmSettlement` (funds release) via Key Vault secp256k1. Before this
  change there was **no idempotency**: a caller retry, failover or crash
  between `send_raw_transaction` and `wait_for_transaction_receipt` would
  sign and submit a second transaction for the same release.
- **Fix:** `SubmissionJournal` boundary around the leg. INTENT persists before
  signing (key = sha256 of `koreId|settlementRef`, payload-hash checked —
  same key + different payload raises `JournalConflictError`). The tx hash
  persists via `mark_submitted` **immediately after dispatch, before the
  receipt wait**. Retries: `CONFIRMED` replays the stored result;
  `SUBMITTED` enters `_recover_in_flight` which fetches the ORIGINAL
  transaction's receipt — confirmed → replay result, unmined/unfetchable →
  `EscrowSubmissionRefused` (never blind-resubmit), reverted → mark FAILED
  and refuse. A failed receipt-wait leaves the record `SUBMITTED` with the
  tx hash so recovery is deterministic.
- **Blocker:** journal is a shared volume or `dbo.kore_submission_journal`
  table — same env dependency as leases for cross-replica dedupe. A recovery
  sweep over `journal.pending()` on startup is recommended for callers.

### services/payment-confirmation-fabric — 2 replicas

- **State:** `pcf/watch.py` sweep loop re-evaluates open payments from
  `railsync.canonical_payment` and emits `krpt.payment.*` transitions.
  Read-only on the DB; downstream dedupe via deterministic message IDs.
  At 2 replicas both pods swept and emitted in parallel — dedupe masked it
  but doubled DB read load and the emit window.
- **Fix:** `pcf-confirmation-watch` leader lease gates each sweep; only the
  fencing-token holder sweeps. `fencing.py` copied into the image via the
  repo-root Dockerfile context.
- **Blocker:** shared lease backend env (above). Per-process `_last` hash map
  re-emits transitions once after restart — accepted, downstream dedupe by
  deterministic message ID covers it.

### services/payment-confirmation-reconciler — 2 replicas, SIGNER (ACTIVE mode)

- **State:** `ReconcileLoop` runs `run_reconcile_cycle`; in ACTIVE mode it
  **(re)transmits signed MT199 / pacs.028** messages to the bank (LICK-signed).
  Two replicas transmitted in parallel → duplicate bank messages. The
  Service Bus consumer dedup (`DedupCache`) is per-replica in-memory — it only
  covered redelivery to the same replica.
- **Fix:** `pcr-reconcile-loop` leader lease gates the cycle; non-leader
  replicas skip (emit `ReconcileCycleSkippedNotLeader`). `fencing.py` vendored
  at service root (isolated build context) + Dockerfile COPY.
- **Blocker:** (a) shared lease backend env; (b) the Service Bus **consumer**
  path remains competing-consumers with per-replica dedup — cross-replica
  exactly-once needs partitioned/session processing or a shared dedup store
  (`SqlSubmissionJournal`); flagged for a follow-up.

### services/signing-portal — 1 replica, 4 gunicorn workers

- **State:** human signing envelopes in an atomic JSON file
  (`signing_store.EnvelopeStore`). `threading.RLock` serialized threads in ONE
  process — 4 workers could interleave read-modify-write and a later writer
  would silently drop an earlier signature (lost update on a signing record).
- **Fix:** `_interprocess_lock` (fcntl.flock / msvcrt.locking on a
  `<envelopes.json>.lock` sidecar) wraps every write-path read-modify-write
  (`_mutate`, `create_envelope`). k8s manifest annotated
  `requires: single-active-leader` — replicas still diverge without a shared
  `SIGNING_STORE_PATH` or a SQL-backed store.
- **Blocker:** none new for current posture; >1 replica needs the shared
  volume or SQL store adapter.

### services/koresettle — was 2 replicas, CRITICAL state posture

- **State:** `SettlementEngine` (services/shared/settlement_modernization.py)
  is **purely in-memory** — state machine, queue, exposure limits, SLA all in
  process RAM. At `replicas: 2` each pod kept a divergent settlement table;
  any pod restart lost all in-flight settlements and their hash-chained
  history.
- **Fix:** manifest pinned to `replicas: 1` with
  `requires: single-active-leader` annotation. An in-memory divergent engine
  is not "HA minus durability" — it is a correctness fault; pinning is the
  honest interim posture.
- **Blocker:** durable engine store (SQL event/ledger persistence for
  SettlementEngine + restart rehydration), or leader-lease + snapshot/restore.
  Until then koresettle must not scale.

### services/korepay — 3 replicas

- **State:** event-sourced; optimistic concurrency (expected_version + SQL
  unique on `(aggregate_id, version)`) makes mutation of one aggregate safe
  across replicas. `POST /payments` idempotency existed via an in-memory
  dedup index on EndToEndId / `X-Idempotency-Key` / instruction hash — but
  the index check → uuid aggregate → `save_new` sequence had a cross-replica
  TOCTOU: two replicas could both miss the index and mint duplicate payments.
- **Fix:** aggregate id is now **pinned to the dedup key**
  (`idem-<sha256(key)>`), so racing initiates converge on ONE event stream —
  the loser hits the expected_version=0 unique constraint and replays the
  winner's snapshot (`duplicate`/`replayed` flags). Same dedup key +
  different instruction hash → 409, never silent resubmit. The instruction
  hash is computed with `endToEndId = e2e or pinned_id` matching the domain's
  `end_to_end_id or agg_id` convention, so retries hash identically.
- **Blocker:** none for `POST /payments`. Batch open / mandate create still
  mint uuid aggregates — same pinned-id pattern applies when those flows gain
  client-supplied idempotency keys (documented follow-up).

### services/korebank-ledger — 3 replicas

- **State:** event-sourced, same optimistic-concurrency store. Domain already
  dedupes `post_journal` on `journal_id` ("journal already posted"), and
  `POST /ledgers/accounts` takes a client-supplied `ledger_id` (deterministic).
- **Fix:** none required — write boundary is already fenced by the stream
  unique constraint plus domain-level journal dedupe.
- **Blocker:** `POST /ledgers/journals` auto-generates `journal_id` when the
  caller omits it — retries without a caller-supplied journal id can
  double-post. Recommend making `journal_id` required for value postings.

### services/korechain-settlement — 3 replicas

- **State:** event-sourced. `POST /assets` takes client `asset_id`
  (deterministic → retry hits the stream constraint). `POST /swaps` mints a
  uuid — a retried swap create double-creates an escrow swap proposal.
  Note: propose-only, no value leg executed here.
- **Fix:** none applied (create-path dedupe on swap identity is a follow-up —
  needs a client swap key; domain has no natural unique field).
- **Blocker:** swap create needs a client-supplied idempotency key to dedupe.

### services/korecustody — 3 replicas

- **State:** event-sourced. `POST /assets` dedupes on ISIN-derived aggregate
  (`load → 409 asset already registered`). `POST /accounts`, `POST
  /instructions` mint uuid aggregates — retry double-creates; settlement
  instructions match on `external_reference` later, mitigating.
- **Fix:** none applied beyond verification — the settlement instruction
  match leg already keys on counterparty `external_reference`.
- **Blocker:** account/instruction create would benefit from caller-supplied
  ids (same pattern as korepay EndToEndId).

### services/koretreasury — 3 replicas

- **State:** event-sourced, optimistic concurrency. Credit/debit carry a
  caller `reference` field but it is not enforced as a dedupe key — a retried
  credit can post twice to the same account stream (different versions, both
  succeed).
- **Fix:** none applied.
- **Blocker:** enforce `reference` uniqueness per account stream at the write
  boundary (domain check or dedupe index). Flagged — treasury postings are
  the highest-value remaining idempotency gap.

### services/sb-event-archiver — 3 replicas

- **State:** consumes Service Bus → archives to SQL. Insert boundary checks
  the archive key and raises `EvidenceConflict` on *different* evidence for
  the same key — the DB unique key is the dedupe.
- **Fix:** none required — idempotent at the write boundary by design.

### services/bank-node, fnb-bank-node, fnb-edge — 2 replicas

- **State:** stateless inbound channel terminators — per-bank HMAC-SHA256
  verification, no local mutation. Safe to scale horizontally.
- **Fix:** none required.

---

## .NET modules (root tree — excludes kapi-ctx*/archive copies)

| Module | State | Fix | Blocker |
|---|---|---|---|
| `Common.Fabric` | Had `RetroOps/Idempotency` (SQL/Redis `IIdempotencyStore`, composite key generator) but **no leader-election/fencing primitive** | Added `Coordination/`: `ILeaderLeaseStore` + `LeaderLease` (epoch fencing token) + `FileLeaderLeaseStore` + `SqlLeaderLeaseStore` (`dbo.kore_leases`, shared with Python services) + `LeaderElector` (`RequireLeader()` → `NotLeaderException`) + `RequiresSingleActiveLeaderAnnotation` | Wire `LeaderElector` into signing/orchestration services that gain replicas; `EnsureTableExistsAsync` must run at startup |
| `KoreIdBankSettlement.Module` | `ForcedSettlementAttemptStore` already persists attempt rows keyed by `idempotency_key` (Postgres `koreid_control.forced_settlement_attempts`) — dedupe at the write boundary exists | Verified | None new |
| `KorePaymentMirror.Module` | `KmaSigningHandler` signs outbound requests per-call (transport HMAC, not value authorization); sweepers/processors in `Services/` run as hosted services | Verified signing ownership is per-request | Hosted sweeper loops should take a `LeaderElector` lease before scaling >1 — follow-up |
| `KoreNet.AccountsOrchestrator.Module` | `LickSigningService` + `ParallelWorkerPool` — worker pool parallelism is in-process; LICK signing per-call | Verified | Pool workers sharing signing authority need the fencing token stamped on signed artefacts when scaled — follow-up |
| `Escrow.Module`, `SovereignEscrow.Module`, `AtomicSettlement.Module`, `SettlementClearing.Module`, `KoreLedger.Module`, `KoreSettlement.Module`, `KoreVault.Module`, `PaymentFinality.Module`, `KoreOrchestrator.Module`, `Enterprise.Orchestration.Module`, `KoreChain.Orchestration.Module`, `KoreIdBankSettlement`, `Validation.Module`, `CardTokenVault.Module` | Request-scoped services over EF Core/Npgsql or Fabric state; no in-module leader election found (epoch usages are domain epochs, not leader epochs); `RetroOps` idempotency available to adopt | `Common.Fabric.Coordination` provided as the integration point | Per-service replica counts not declared in-repo for most modules — each service must adopt `LeaderElector` (or carry `requires: single-active-leader`) before scaling; idempotency adoption via existing `IIdempotencyStore` where absent |

---

## Scaling-safety invariants (what "done" means per workload)

1. **Single-writer:** a sweep/converge/sign loop runs on at most one pod —
   enforced by `LeaderElector`, not by convention.
2. **Fenced signing:** the fencing token (`epoch`) is checked at the moment
   of the privileged action; stale holders are refused, not warned.
3. **Journaled external legs:** INTENT persisted before the leg, submission
   reference persisted at dispatch, outcome reconciled from the ORIGINAL
   submission — never blind-resubmit.
4. **Write-boundary dedupe:** payment identity + instruction hash pinned to a
   DB-enforced unique key (deterministic aggregate id / unique constraint /
   upsert), not an in-process cache.
5. **Honest annotation:** a workload that cannot meet 1–4 today carries
   `requires: single-active-leader` in its manifest until it can.
