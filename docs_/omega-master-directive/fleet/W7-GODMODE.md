# W7-GODMODE — Truth wiring for `execute_godmode_autonomous_orchestrator.py`

**Scope:** `Scripts/execute_godmode_autonomous_orchestrator.py` (~3.7k lines,
14-phase godmode orchestrator). One file changed; no commit made.

## Legs found (money path)

All real HTTP egress funnels through `api_call()` (multi-base failover,
`requests`). Payment-moving legs live in two functions:

### `execute_payment()` — per-payment multi-rail pipeline (used by Phase 0 Lara
Lavi SWIFT IOLTA x4, Phase 0B domestic SAMOS x3, Phase 1 PayShap + RTC)

| Step | Endpoint | Leg id | Wired? |
|---|---|---|---|
| 2 | `mx/pacs008/generate` | — | **No** — message generation, not dispatch/settle/confirm; regenerating is harmless and it carries fresh mx_msg_id anyway |
| 3 | `pasa/nodedesk/submit` | `nodedesk_submit` | **Yes** (dispatch; skipped for PayShap/RTC by design) |
| 4 | `ach/wire/submit` (SWIFT), `payshap/submit`, `rtc/submit`, `pasa/{rail}/submit` | `rail_submit` | **Yes** (the rail dispatch) |
| 5 | `pasa/acknowledgment/verify` | `ack_verify` | **Yes** (confirm) |
| 6 | `pasa/clearing/execute` | `clearing_execute` | **Yes** (settle) |
| 7 | `settlement/execute` | `settlement_execute` | **Yes** (settle) |
| 8 | `pasa/nodedesk/crossing/confirm` | `crossing_confirm` | **Yes** (confirm) |
| 9–12 | LICK sigs (local), `uv/broadcast` x31, `omnifinal/*` x6, `ull/broadcast` | — | **No** — notification/orchestration fan-out, no money identity; left unguarded deliberately |

### `execute_release_procedure()` — post-payment vault ops (Phase: release)

| Endpoint | Leg id | Wired? |
|---|---|---|
| `vault/release` (`RELEASE_FUNDS_FROM_VAULT`) | `vault_release` | **Yes** — money movement, now durably guarded + decision recorded |
| `vault/pairings/dissolve`, `vault/master/sync`, `ull/broadcast`, `vault/pairings/reinstate` | — | **No** — vault bookkeeping/notification; results now captured into honest flags instead of hardcoded `True` |

## What was wired

- **Import:** `PaymentGuard`, `record_script_decision`, `wire_idempotency_key`
  from `Scripts/payment_idempotency.py` (same pattern as W6
  `rb_bank_payout_generic.py` / `execute_nv_group_100m_zar_lick_uv_omniview.py`).
- **Stable identity:** `_payment_base_id()` =
  `GODMODE:{reference}:{amount}:{currency}:{rail}:{beneficiary account|proxy}` —
  config-derived only; `kore_id`/`uetr`/UUIDs deliberately excluded so the
  instruction hash is stable across reruns. Per-leg `payment_id` =
  `{base}:{leg}` (avoids `PaymentConflict` across legs of one payment).
- **`_guarded_api_call()`** wraps `api_call` for the 7 payment legs +
  `vault/release`: durable `claim()` before dispatch, `finish()` with
  `acknowledged`/`rejected` (HTTP 4xx)/`indeterminate` (timeout, conn-error,
  5xx, anything non-2xx) after. `duplicate`/`indeterminate` claims return a
  synthetic `guard_blocked` result — **fail-closed, never resubmits**; the
  payment pipeline aborts early via `_blocked()` and records a
  `fail_closed` decision. Guard exceptions (e.g. `PaymentConflict`) raise —
  also fail-closed.
- **Deterministic `X-Idempotency-Key`:** guarded calls pass
  `wire_idempotency_key(payment_id, instruction)` into `api_call`, which now
  accepts `idempotency_key` and sets both header casings; unguarded calls keep
  fresh UUIDs (unchanged).
- **Decisions:** `record_script_decision` on real outcomes only —
  `accept_for_purpose` (`GODMODE_RAIL_DISPATCH`, evidence_ref `koreid:…:uetr:…`)
  when the rail leg is API-acknowledged; `fail_closed`
  (`GODMODE_IDEMPOTENT_BLOCK` / `GODMODE_PAYMENT_INDETERMINATE`) for blocked or
  fully-unconfirmed payments; `accept_for_purpose` (`GODMODE_VAULT_RELEASE`)
  on vault release ack. `canonicalEvidenceClass: None` + `truthNote` added to
  payment and release results. No `BeneficiaryCredit`/`EndToEnd` minted.

## Fabricated defaults stripped (payment path only)

- Step statuses no longer hardcode `SUBMITTED`/`ACKNOWLEDGED`/`CLEARED`/
  `SETTLED`/`FINAL`/`COMPLETED`: now `… if api_success else "UNCONFIRMED"`;
  clearing/settlement steps report `API_ACKNOWLEDGED` (ack ≠ settled);
  `NodeDeskStatus.FINAL` → `VERIFIED` only on real crossing-confirm 2xx.
- Payment `status`: `COMPLETED`→`DISPATCHED`, `settlement_status`:
  `SETTLED`→`UNCONFIRMED` (all-critical-2xx case); `SUBMITTED`→`UNCONFIRMED`
  (none case); `visibility_state` `SPENDABLE`→`AVAILABLE`.
- Broadcast labels: UV `PAYMENT_COMPLETED`→`PAYMENT_DISPATCHED`,
  `SETTLED`→`API_ACKNOWLEDGED`; ULL `SETTLEMENT_COMPLETE`→`PAYMENT_DISPATCHED`,
  `SPENDABLE`→`AVAILABLE`.
- Release flags (`vault_released`, `pairings_dissolved`, …) now reflect actual
  API results; `release_status` `COMPLETED`→`DISPATCHED`; release procedure
  summary `COMPLETED`→`PARTIAL` unless every release dispatched.
- **Safety gate added:** `main()` now passes only `status == "DISPATCHED"`
  payments to `execute_release_procedure` — previously any returned payment
  (including failed/blocked) triggered `RELEASE_FUNDS_FROM_VAULT`.

Phase-aggregation checks updated to count `DISPATCHED` alongside `COMPLETED`.

## Deliberately left

- Phases 2–13 orchestration calls (`golive/execute`, `fleet/deploy`,
  `ledger/sync`, `gfo/execute` incl. `FORCED_SETTLEMENT_POST`,
  `PasaBridge/submit/*`, `transfers/complete`, etc.) — fleet/system ops with
  no per-payment identity to dedupe against; no amounts/beneficiaries. Not
  payment dispatch legs.
- `mx/pacs008/generate` — message generation artifact, not money movement.
- UV/OmniFinal/ULL broadcast fan-out — notification-only.
- Phase-level `status: "COMPLETED"` labels on non-money phases — orchestration
  bookkeeping, not payment truth claims.
- `--dry-run`: `KORENET_DRY_RUN` still short-circuits `api_call` to mocks;
  `_guarded_api_call` skips durable claims entirely in dry-run so simulation
  never pollutes the idempotency store. Live posture unchanged.

## Verification

```
python -m py_compile Scripts/execute_godmode_autonomous_orchestrator.py
→ COMPILE_OK
```

`git diff --stat`: 1 file, +428/−47. Not committed.
