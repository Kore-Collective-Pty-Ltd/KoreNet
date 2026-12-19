# DRAFT AMENDMENT — RB-PAYROLL-VAULT-PREFUND-MULTI-001

**Status: DRAFT — NOT RATIFIED — NOT APPLIED.**
This document is the evidence checklist required before `status: BLOCKED` in
`config/runbooks/rb-payroll-vault-prefund-multi-001.yaml` may be flipped to
EXECUTABLE. It does not itself change the runbook status, and nothing in the
accompanying implementation is armed, deployed, or capable of moving funds
without the full governed path (RS256 approval envelope(s) verified by the
executor, exact confirmation phrase, PNR preflight pass, kill-switch disarmed,
per-leg evidence below).

Authored: branch `feat/vault-to-vault-credit-adapter` (worktree), as part of the
NO_VAULT_TRANSFER_ADAPTER blocker remediation.

---

## 1. What the implementation now provides

| Piece | Location |
|---|---|
| Governed vault-to-vault credit adapter | `Scripts/vault_transfer_adapter.py` |
| Complete runbook implementation (was a 23-line stub) | `runbooks/RB-PAYROLL-VAULT-PREFUND-MULTI-001.py` |
| Offline test harness (24 tests, all passing) | `tests/test_rb_payroll_vault_prefund_multi_001.py` |

Execution path when armed: `runbooks_execute` (executor verifies RS256 maker
envelope, plus checker envelope if the spec gains `dualApprovalRequired`) →
subprocess with `KORENET_*` env → runbook gates (runbook id, exact phrase,
execution intent, forbidden-parameter refusal) → pairing validation against
`config/vaults/emergency-payroll-sovereign-vault-pairing.yaml` `hubToCorridors`
→ per leg: shape + evidence gates → PNR preflight (kill-switch + Armed state,
fail-closed on any network/parse failure) → `POST /api/transfer/vault-to-vault`
(real primitive, `TransferController.VaultToVaultTransfer` →
`TransferHandler.ProcessVaultTransferAsync`, which itself runs policy engine,
compliance monitoring and the SettlementTruth outcome decision) → post-execution
read-back of both vault balances. Ambiguous outcomes (transport failure
mid-POST, 5xx, unparseable or identifier-less acknowledgement, unreadable
balance) fail the leg as AMBIGUOUS with `compensationRequired: true` — never
success. Batch policy is STOP_ON_FIRST_FAILURE: no partial application; every
leg (including un-attempted ones) gets a compensating evidence record.

## 2. Evidence that MUST be attached before the status flip

### 2.1 Amount ratification (blocker AMOUNTS_UNRATIFIED)

The YAML contract still declares intent-only legs (ZAR 10B; USD/EUR/GBP 1B).
The corrected legs per the payroll ratification package are —
**PROPOSED-UNRATIFIED** (the ratification package
`.devin-tmp/payroll-ratification-package-20261219.md` lives in the main repo
checkout and was not readable from the implementation worktree; these figures
are reproduced from the owner's corrected-leg instruction, not from the package
itself):

| Currency | Amount (proposed-unratified) |
|---|---|
| ZAR | 2,289,915,508.80 |
| USD | 57,094,769.16 |
| EUR | 40,015,990.80 |
| GBP | 13,871,124.00 |
| CAD | 2,597,556.84 |

Required before arming:

- [ ] The ratification package itself attached/readable, with per-leg amounts
      matching the YAML contract exactly. Any mismatch amends the YAML first.
- [ ] The YAML `intent.declaredLegs` corrected to the ratified figures —
      including the CAD leg, which the current YAML omits entirely.
- [ ] Per-leg `approvalRef` artefacts referencing the owner-authorised approval
      envelope(s) whose `parametersSha256` covers the exact `legs` parameter
      payload. Note the runbook `movesMoney: true`, so
      `Scripts/mint_approval_envelope.py` requires `--i-understand-money-movement`.

### 2.2 Vault pairing registration (NEW finding)

The YAML's declared target vault ids — `FNB_ZAR_NOMFC_PRIMARY`,
`CITIUS33_USD_CORRIDOR`, `CITIUS33_EUR_CORRIDOR`, `CITIUS33_GBP_CORRIDOR` — do
**not** appear as `to_vault_id` entries in
`config/vaults/emergency-payroll-sovereign-vault-pairing.yaml` `hubToCorridors`
(the registry declares e.g. `FNB_ZAR_NOMFC_PRIMARY -> STANDBANK_ZAR_CORRIDOR`
and `-> CITIUS33_CORRIDOR`, not the per-currency corridor ids). The runbook now
fails closed on any leg whose (from, to) pairing is not declared.

Required before arming:

- [ ] Either the pairing registry amended (governed change) to declare the exact
      per-currency corridor vault pairings, or the leg vault ids corrected to
      vaults that genuinely exist in the registry — with evidence of which.
- [ ] Source vault per leg identified explicitly (`fromVaultId`). The YAML legs
      currently declare only `toVaultId`; the implementation requires both.

### 2.3 Funding-source evidence, bank-confirmed (per leg)

- [ ] For every leg: `evidence.bankEvidenceRefs` pointing at captured,
      collected bank statement entries (`settlement.inward_statement_entries` /
      `settlement.bank_statement_entries`) covering the source vault's balance
      for the leg amount — the same recognise-once evidence discipline as
      `db/migrations/20260908_vault_attributions.sql`. Internal ledger entries
      are refused in code and must not be offered.
- [ ] Nostro coverage evidence per currency for the corridor accounts named in
      the pairing registry.

### 2.4 Upstream capability gaps (honest inventory)

These are real gaps found while implementing. None are fabricated away; the
adapter fails closed at each boundary:

1. **`VaultTransferRequest.Amount` is a `double`** on the controller
   (`KoreNet.API/Controllers/TransferController.cs`). At the magnitudes of the
   ratified legs (e.g. ZAR 2,289,915,508.80) a double cannot represent cents
   exactly — sub-unit precision is silently lost. Before arming, the contract
   should be decimal (or minor-units integer) end-to-end, or the owner must
   explicitly accept cent-level rounding per leg. **This is a correctness gate,
   not a cosmetic one, at payroll-prefund magnitudes.**
2. **No per-currency corridor vaults exist in the pairing registry** (see 2.2) —
   the vault topology the YAML assumes has never been declared.
3. **The vault-balance read-back** (`GET /api/vault/{vaultId}/balance`) returns
   whatever the vault service currently reports; there is no independent
   post-transfer attestation primitive tying the read-back to the specific
   transfer id. The adapter treats an unreadable read-back as ambiguous (never
   success), but a stronger upstream primitive — a transfer-scoped attestation
   endpoint — should be built before high-value batches rely on this path.
4. **No automatic reversal primitive exists** for a completed leg, by design:
   reversal is itself a governed operation. The runbook therefore never
   auto-compensates completed legs; the evidence pack enumerates them for the
   human remediation path. If automatic compensation is ever required, it must
   be built as its own gated primitive — not added as a quiet flag here.
5. **`TransferHandler.ProcessVaultTransferAsync` hardcodes `Currency = "USD"`**
   in its policy/compliance requests regardless of the actual leg currency.
   Multi-currency legs (EUR/GBP/CAD) will be policy-evaluated as USD. This must
   be fixed upstream or the policy engine's verdicts on non-USD legs are not
   evidence of anything.

### 2.5 Executor / ceremony prerequisites

- [ ] `RB-PAYROLL-VAULT-PREFUND-MULTI-001` present in
      `config/runbooks/approval-mint-allowlist.txt` (verify — it is derived
      from the registry; check `Scripts/build_approval_mint_allowlist.py`).
- [ ] PNR preflight endpoint reachable from the executor environment and the
      go-live state genuinely `Armed` by the owner for the ceremony window.
- [ ] Kill-switch verified disarmed at ceremony time — and the owner aware
      that arming it mid-batch is the intended emergency stop.
- [ ] Dry-run evidence pack reviewed: run once with `execute` absent/false,
      confirm every leg is `PLANNED` and every refusal surface is understood.

## 3. What happens end-to-end TODAY if someone armed the runbook

Honest trace, current state of this branch:

1. The executor verifies the RS256 envelope(s) + phrase and spawns the script.
2. Script gates pass only with correct runbook id, exact phrase, intent object.
3. `validate_pairing_declared` loads the pairing registry. **Every leg using the
   YAML's declared vault ids fails closed here** (`PAIRING_NOT_DECLARED`) because
   `CITIUS33_USD_CORRIDOR` etc. are not in `hubToCorridors`. Nothing is
   transmitted. The audit trail records RUNBOOK_EXECUTION_FAILED.
4. If legs were rewritten to declared pairings (e.g. FNB_ZAR_NOMFC_PRIMARY →
   STANDBANK_ZAR_CORRIDOR) but evidence were missing/insufficient, the adapter
   refuses per leg before any transport (`MISSING_LEG_EVIDENCE` /
   `FUNDING_EVIDENCE_NOT_BANK_CONFIRMED`).
5. With full evidence and `execute: true`: PNR preflight must pass (any failure
   refuses). Only then does the real POST happen; the leg completes only on an
   acknowledged response plus successful dual balance read-back.

So even fully armed today, **no funds can move** until at minimum the pairing
registration gap (2.2) is closed — the implementation fails closed at exactly
that boundary, as designed.

## 4. What this amendment is NOT

- Not a status flip. `status: BLOCKED` stays until the owner ratifies.
- Not a gate weakening. The confirmation phrase, executor envelope verification,
  PNR preflight and kill-switch posture are untouched.
- Not a claim that the vault-to-vault primitive is production-proven for these
  magnitudes — see gaps 1 and 5 in §2.4, both of which are upstream of this
  adapter and neither of which this document waves through.
